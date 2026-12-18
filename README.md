# 用腰部惯性传感器识别六类人体活动

东北大学计算机系统与工程学院 · 人工智能专业 · 李勤飞（20245632）

给定一段 2.56 秒的腰部惯性信号，预测受试者正在平走、上楼、下楼、坐、站还是卧。用从未参与训练的受试者检验模型，考察腰部传感器能为下肢外骨骼的上层运动模式识别提供多少信息。标签的时间尺度是活动窗口，数据集中没有关节力矩、步态相位或外骨骼控制指令。

**课程报告**　[PDF](机器学习项目报告_李勤飞_20245632.pdf) · [可编辑 Word](机器学习项目报告_李勤飞_20245632.docx)

## 实验结果

| 双传感器模型 | 三折验证宏 F1（均值 ± 标准差） | 独立测试准确率 | 独立测试宏 F1 |
|---|---:|---:|---:|
| 多项逻辑回归 | 0.9100 ± 0.0219 | **91.86%**（2,707/2,947） | **0.9159** |
| 极端随机树 | **0.9114** ± 0.0182 | 91.28%（2,690/2,947） | 0.9096 |

按事先确定的三折验证规则，主模型为极端随机树。两种模型的验证均值相差 0.14 个百分点，独立测试上逻辑回归的宏 F1 反高 0.63 个百分点。9 人的测试结果不足以判断哪种模型对新使用者普遍占优。

对主模型重新调参后，单用加速度、单用陀螺仪的测试宏 F1 分别为 **0.8598、0.7833**。融合两种传感器的得分分别高 4.98、12.63 个百分点。融合模型将 83 个坐姿窗口判成站姿，将 61 个下楼窗口判成上楼。891 个楼梯窗口中有 48 个被判为平走（5.39%）。对仿真中的上层活动识别，后两类错误尤其值得单独评价。此处统计单位是相互重叠的窗口，无法据此推算每次上下楼的控制切换错误率。

![主模型对9名独立测试受试者的混淆矩阵，颜色为行归一化比例，格内为窗口数](results/figures/confusion_matrix.png)

## 数据来源

UCI **Human Activity Recognition Using Smartphones**（编号 240）。30 名 19–48 岁志愿者腰部佩戴 Samsung Galaxy S II，三轴加速度计与三轴陀螺仪以 50 Hz 记录运动。发布者对信号滤波并按 128 帧切窗，相邻窗口重叠 50%。官方分发的窗口另外提供估计的三轴身体加速度，以及 561 维预计算特征。项目从窗口内的时序信号构造特征。划分单位是受试者，相邻重叠窗口属于同一个人，因此不会跨训练、验证或测试边界。[UCI 数据说明与许可](https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones) · [原始论文](https://www.esann.org/sites/default/files/proceedings/legacy/es2013-84.pdf)

数据署名为 Jorge Reyes-Ortiz、Davide Anguita、Alessandro Ghio、Luca Oneto 和 Xavier Parra。UCI 当前标示许可为 CC BY 4.0，2012 年原包 README 还载有非商业使用条款。本项目用于课程研究，通过脚本从 UCI 下载数据，公开仓库中仅保留来源记录、代码和派生结果。[数据 DOI](https://doi.org/10.24432/C54S4K) · [许可全文](https://creativecommons.org/licenses/by/4.0/) · [原包校验与来源记录](data/SOURCE.md)

| 官方集合 | 人数 | 平走 | 上楼 | 下楼 | 坐 | 站 | 卧 | 窗口总数 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 训练与验证 | 21 | 1,226 | 1,073 | 986 | 1,286 | 1,374 | 1,407 | 7,352 |
| 独立测试 | 9 | 496 | 471 | 420 | 491 | 532 | 537 | 2,947 |

按训练集多数类一律预测为“卧”，在独立测试集上可答对 537/2,947 个窗口，准确率为 18.22%。各类样本数不同，因此调参时采用六类等权的宏平均 F1。

## 从时序到特征

取每窗的三轴总加速度（含重力，单位 g）和三轴角速度（rad/s），各补一条三轴向量模长序列。从这 8 条序列各提取均值、标准差、均方根、极差、四分位距、相邻差绝对值均值、非直流主频、指定频带功率占比，共 64 维。前两项可帮助区分设备朝向和运动幅度，模长减小对佩戴方向的依赖。频带占比取去均值后 0.75–3.25 Hz 内的 FFT 功率除以全部正频率功率，用于描述有节律的运动。每窗的频率间隔为 50/128 ≈ 0.391 Hz，主频不能直接当作精确的步频测量。

脚本先检查标签、受试者编号和每窗长度。零散非有限读数在该窗该轴内按时间插值，端点使用最近的有效值。实测开发集和测试集均无缺失。另用开发集各轴的窗内绝对峰值计算上限 Q3 + 3 × IQR，开发集 5 窗超过陀螺仪 Y 轴上限，测试集 0 窗越限。仅凭峰值不能区分动作冲击和测量错误，故全部保留。每轴阈值和计数均写入审计文件。

## 调参与评价

固定种子 **42**，打乱官方训练集的 21 个受试者编号，均分为三组。轮流留出 7 人验证，用另外 14 人训练。对每组候选超参数，先在每折计算六类宏平均 F1，再对三折等权取均值。插补器、标准化器和类别权重都只用当前折训练数据拟合。

| 模型 | 调参空间 | 固定设置 |
|---|---|---|
| 逻辑回归 | C 取 0.1、1、10 | 标准化，多项分类，类别平衡权重，最多 2,000 次迭代 |
| 极端随机树（ExtraTrees） | 每次分裂候选特征数取特征数平方根或 70%，叶节点最少样本数取 1 或 3 | 120 棵树，类别平衡权重 |

在双传感器模型中按三折宏平均 F1 选出主模型。在相同折上分别用 32 维加速度特征、32 维角速度特征对主模型重新调参。确定配置后，用全部 21 人重新训练，最后对同一批 9 位测试人员的窗口打分，保留每个模型的逐窗预测。交叉验证的标准差描述折间波动。

## 复现

使用 Python 3.12 和 CPU 即可。已安装 `uv` 的 Windows 机器可在 PowerShell 中运行下列命令。下载脚本初次需要网络，此后使用校验过的本地缓存。

```powershell
Set-Location (Join-Path $HOME 'ml_project')
uv venv --python 3.12 --allow-existing .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.\.venv\Scripts\python.exe src/download_data.py
.\.venv\Scripts\python.exe src/run_experiment.py
```

在 Linux/macOS 或已激活的 Python 3.12 虚拟环境中，进入仓库根目录，依次执行 `python -m pip install -r requirements.txt`、`python src/download_data.py`、`python src/run_experiment.py`。如需保留现有结果，可加 `--output results_rerun`。下载失败时可按 [手动下载步骤](data/SOURCE.md) 将官方压缩包放入缓存。

实验完成后，从同一环境运行 `python scripts/build_report.py`，即可从默认 `results/` 重建根目录中的中文 Word 和 PDF 报告。在上面的 Windows 配置中用 `.\.venv\Scripts\python.exe` 代替 `python`。报告使用 python-docx 排版。转 PDF 需要可调用的 LibreOffice 或本机支持 docx2pdf 的文字处理器。只需 Word 时可加 `--docx-only`。

本次交付已在同一软件环境、不同工作目录下独立重跑。两次生成的 7 个 CSV 和 `audit.json` 逐字节相同。逐窗核对后，2,947 个测试标签和受试者编号全部与 UCI 文件一致。`predictions.csv` 本次文件的 SHA-256 为 `bbfc75db12103e3b1e0475babf0119216f4016c8d744ad33c4d2b4be388a7021`，可在 PowerShell 用 `Get-FileHash results/predictions.csv` 检查。

### 文件索引

| 文件 | 用途 |
|---|---|
| [src/download_data.py](src/download_data.py) | 获取、解压并校验官方文件 |
| [src/har_features.py](src/har_features.py) | 读取数据、缺失处理、时频特征和峰值筛查 |
| [src/run_experiment.py](src/run_experiment.py) | 按人分折、调参、评估、消融，导出预测 |
| [src/har_plots.py](src/har_plots.py) | 从实测结果绘制分布、混淆矩阵和消融图 |
| [scripts/build_report.py](scripts/build_report.py) | 读入实验结果并生成课程报告 |
| [results/audit.json](results/audit.json) | 软件版本、特征名、折内人员编号、缺失和异常统计 |
| [results/cv_results.csv](results/cv_results.csv) | 每种参数的逐折分数、均值、标准差和入选标记 |
| [results/model_metrics.csv](results/model_metrics.csv) · [results/ablation.csv](results/ablation.csv) | 两种模型的结果与三种传感器组合的比较 |
| [results/class_metrics.csv](results/class_metrics.csv) · [results/subject_metrics.csv](results/subject_metrics.csv) | 各类与各受试者的指标 |
| [results/predictions.csv](results/predictions.csv) · [results/confusion_matrix.csv](results/confusion_matrix.csv) | 官方测试集行号（从 1 起）、受试者、真值、预测及主模型混淆矩阵 |
| [results/figures/](results/figures/) | 可单独查看的高清图表 |

## GitHub

仓库上传后补充。创建、推送与公开访问验证步骤见 [GitHub 上传操作说明](GitHub%20上传操作说明.md)。
#   M e a c h i n e L e a r n i n g _ h o m e w o r k  
 