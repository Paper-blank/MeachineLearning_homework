"""Run grouped tuning, held-out evaluation, sensor ablation and descriptive audits."""
import argparse
import csv
import json
import platform
from importlib.metadata import version
from pathlib import Path

import numpy as np
from sklearn.base import clone
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from har_features import CHANNELS, NAMES, audit_peaks, load_split, make_features, repair_windows
from har_plots import plot_results


ROOT = Path(__file__).resolve().parents[1]
SEED = 42
LABELS = np.arange(1, 7)
ACTIVITY = ["Walk", "Upstairs", "Downstairs", "Sitting", "Standing", "Lying"]


def csv_file(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def split_subjects(subjects):
    ids = np.random.default_rng(SEED).permutation(np.unique(subjects))
    folds, summary = [], []
    for i, held_out in enumerate(np.array_split(ids, 3), 1):
        mask = np.isin(subjects, held_out)
        folds.append((np.flatnonzero(~mask), np.flatnonzero(mask)))
        summary.append(dict(fold=i, training_subjects=np.unique(subjects[~mask]).tolist(),
                            validation_subjects=np.unique(subjects[mask]).tolist(),
                            train_windows=int((~mask).sum()), val_windows=int(mask.sum())))
    return folds, summary


def metrics(y, pred):
    p, r, f, _ = precision_recall_fscore_support(
        y, pred, labels=LABELS, average="macro", zero_division=0)
    return dict(accuracy=accuracy_score(y, pred), macro_precision=p, macro_recall=r, macro_f1=f)


def models():
    median = SimpleImputer(strategy="median", keep_empty_features=True)
    return {
        "LogisticRegression": (
            make_pipeline(clone(median), StandardScaler(),
                          LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED)),
            {"logisticregression__C": [0.1, 1, 10]}),
        "ExtraTrees": (
            make_pipeline(clone(median), ExtraTreesClassifier(n_estimators=120, n_jobs=3,
                          random_state=SEED, class_weight="balanced")),
            {"extratreesclassifier__min_samples_leaf": [1, 3],
             "extratreesclassifier__max_features": ["sqrt", 0.7]}),
    }


def tune(name, subset, x, y, folds, log):
    pipeline, grid = models()[name]
    search = GridSearchCV(pipeline, grid, scoring="f1_macro", cv=folds, refit=True,
                          n_jobs=1, error_score="raise").fit(x, y)
    for j, params in enumerate(search.cv_results_["params"]):
        row = dict(model=name, sensors=subset, params=json.dumps(params, sort_keys=True),
                   selected=int(j == search.best_index_))
        for k in range(len(folds)):
            row[f"fold{k+1}_f1"] = search.cv_results_[f"split{k}_test_score"][j]
        row.update(cv_f1=search.cv_results_["mean_test_score"][j],
                   cv_sd=search.cv_results_["std_test_score"][j])
        log.append(row)
    return search


def describe_search(search):
    return dict(params=json.dumps(search.best_params_, sort_keys=True), cv_f1=search.best_score_,
                cv_sd=search.cv_results_["std_test_score"][search.best_index_])


def prepare(root, split):
    raw, y, ids = load_split(root, split)
    repaired = repair_windows(raw)
    peaks = np.nanmax(np.abs(raw), axis=2)
    x = make_features(raw)
    info = dict(windows=len(y), subjects=np.unique(ids).tolist(), raw_nonfinite=repaired,
                feature_nonfinite=int((~np.isfinite(x)).sum()),
                class_counts=dict(zip(ACTIVITY, np.bincount(y)[1:].tolist())))
    return x, y, ids, peaks, info


def run(raw_dir, output):
    output.mkdir(exist_ok=True, parents=True)
    x, y, subjects, peaks, train_info = prepare(raw_dir, "train")
    folds, fold_info = split_subjects(subjects)
    for a, b in folds:
        assert not np.intersect1d(subjects[a], subjects[b]).size
        assert np.array_equal(np.unique(y[a]), LABELS) and np.array_equal(np.unique(y[b]), LABELS)
    cv_log, fitted = [], {}
    # Select the primary model and tune both reduced versions before reading the test set.
    for model in models():
        print(f"Tuning {model}, both sensors", flush=True)
        fitted[model] = tune(model, "both", x, y, folds, cv_log)
    winner = max(fitted, key=lambda model: fitted[model].best_score_)
    masks = {key: [i for i, name in enumerate(NAMES) if name.startswith(prefix)]
             for key, prefix in [("acc_only", "total_acc"), ("gyro_only", "body_gyro")]}
    reduced = {}
    for subset, cols in masks.items():
        print(f"Tuning {winner}, {subset}", flush=True)
        reduced[subset] = tune(winner, subset, x[:, cols], y, folds, cv_log)

    xt, yt, test_people, test_peaks, test_info = prepare(raw_dir, "test")
    assert not np.intersect1d(subjects, test_people).size
    predictions = {model: s.predict(xt) for model, s in fitted.items()}
    model_rows = [dict(model=m, **describe_search(s), **metrics(yt, predictions[m]))
                  for m, s in fitted.items()]
    ablations = [dict(sensors="both", model=winner, dimensions=x.shape[1],
                      **describe_search(fitted[winner]), **metrics(yt, predictions[winner]))]
    for subset, s in reduced.items():
        pred = s.predict(xt[:, masks[subset]])
        predictions[subset] = pred
        ablations.append(dict(sensors=subset, model=winner, dimensions=len(masks[subset]),
                              **describe_search(s), **metrics(yt, pred)))
    best = predictions[winner]
    matrix = confusion_matrix(yt, best, labels=LABELS)
    by_class = precision_recall_fscore_support(yt, best, labels=LABELS, zero_division=0)
    activities = [dict(activity=label, precision=p, recall=r, f1=f, support=int(n))
                  for label, p, r, f, n in zip(ACTIVITY, *by_class)]
    by_subject = []
    for subject in np.unique(test_people):
        select = test_people == subject
        by_subject.append(dict(subject=int(subject), windows=int(select.sum()),
                               **metrics(yt[select], best[select])))
    pred_rows = [dict(test_row=i+1, subject=int(test_people[i]), truth=int(yt[i]),
                      **{s: int(v[i]) for s, v in predictions.items()}) for i in range(len(yt))]
    audit = dict(seed=SEED, primary_model=winner, channels=CHANNELS, window_length=128,
                 features=NAMES, train=train_info, test=test_info, folds=fold_info,
                 peak_audit=audit_peaks(peaks, test_peaks), python=platform.python_version(),
                 versions={p: version(p) for p in ["numpy", "scipy", "scikit-learn",
                           "matplotlib", "threadpoolctl", "joblib"]})
    (output / "audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    for filename, rows in [("cv_results", cv_log), ("model_metrics", model_rows),
                           ("ablation", ablations), ("class_metrics", activities),
                           ("subject_metrics", by_subject), ("predictions", pred_rows)]:
        csv_file(output / f"{filename}.csv", rows)
    csv_file(output / "confusion_matrix.csv",
             [dict(actual=label, **dict(zip(ACTIVITY, row))) for label, row in zip(ACTIVITY, matrix)])
    plot_results(output / "figures", matrix, ACTIVITY, train_info, test_info, ablations)
    print(f"Primary model: {winner}. Test macro-F1: {metrics(yt, best)['macro_f1']:.4f}", flush=True)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--data", type=Path, default=ROOT / "data/raw/UCI HAR Dataset")
    args.add_argument("--output", type=Path, default=ROOT / "results")
    parsed = args.parse_args()
    with threadpool_limits(limits=1, user_api="blas"):
        run(parsed.data, parsed.output)
