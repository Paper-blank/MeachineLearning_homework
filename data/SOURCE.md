# 数据来源与校验

本项目使用 UCI Machine Learning Repository 的 **Human Activity Recognition Using Smartphones**（编号 240）。Jorge Reyes-Ortiz、Davide Anguita、Alessandro Ghio、Luca Oneto 与 Xavier Parra 发布此数据。项目按官方提供的受试者划分读取数据，由时序窗口重新构造特征。

- [数据集记录与采集说明](https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones)
- [数据集 DOI](https://doi.org/10.24432/C54S4K)
- [UCI 官方压缩包](https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip)
- [原始研究论文，ESANN 2013，第 437–442 页](https://www.esann.org/sites/default/files/proceedings/legacy/es2013-84.pdf)

30 名 19–48 岁志愿者在腰部佩戴 Samsung Galaxy S II。加速度计和陀螺仪以 50 Hz 采样，研究者用录像手工标注六类活动。官方已经对信号滤波，按 2.56 s、50% 重叠率分窗。加速度以重力加速度 g 为单位，角速度以 rad/s 为单位。每窗包含 128 个采样时刻。原包另提供 561 维特征文件与受试者编号、活动标签。

## 许可与署名

UCI 当前落地页标注 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。历史压缩包的 README.txt 同时要求发表时引用原始论文，并载有禁止商业用途的说明。本项目用于非商业课程分析，保留原文件及说明，公开代码仓库通过脚本引用官方数据来源。项目计算的统计特征、预测与评估指标为二次分析结果。

## 获取与完整性

在项目根目录运行 `python src/download_data.py`。若环境无法自动下载，可在浏览器保存上述官方压缩包为 `data/downloads/uci-har-240.zip`，然后重跑命令。压缩包与解压后的数据不纳入 Git。

| 校验对象 | SHA-256 |
| --- | --- |
| 2026-12-12 获取的外层官方压缩包（61,005,872 字节） | `c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031` |
| 内层 UCI HAR Dataset.zip | `2045e435c955214b38145fb5fa00776c72814f01b203fec405152dac7d5bfeb0` |

校验值取自本次获取的官方文件，用于锁定版本。脚本校验两层压缩包，并将原文档和数值文本完整提取到 `data/raw/UCI HAR Dataset/`。再次运行时将核对已有文本文件的大小及 CRC。
