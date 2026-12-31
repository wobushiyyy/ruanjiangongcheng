青河流域洪水预报系统（二期）
基于一期新安江模型正向模拟与率定程序，扩展为可运行的“数据进 → 预报出 → 产品签发”闭环系统，覆盖 UC1~UC5 五个核心用例。

1. 流域与数据
流域：青河流域（虚拟教学流域），面积 2000 km²，出口青河水文站，中游青河水库。

时段长 Δt = 6 h，流量换算系数 U = F/(3.6Δt) = 92.6 (m³/s)/(mm/6h)。

6 个雨量站（青岭、石林、溪口、龙潭、白沙、梅溪），泰森权重见 data/basin_info.csv。

4 场洪水：events/event1~3.csv 用于率定，event4.csv 用于检验；初始状态来自 data/events_index.csv。

预警标准：警戒流量 500 m³/s、保证流量 900 m³/s（data/防汛特征值.csv）。

2. 文件清单

| 文件 | 内容 |
| --- | --- |
| xaj_model.py 等 5 个一期文件 | 正向模拟、校验、率定、评定、敏感性分析（算法零改动） |
| config.py / domain.py / db.py | 路径常量、状态机、SQLite 建表 |
| qc_service.py | UC5 数据入库与质控（缺测/负值/乱序/阈值告警） |
| param_service.py | UC4 参数集版本化、激活与回滚 |
| forecast_service.py | UC1 预报流水线 + 输入/参数快照留痕 |
| signoff_service.py | UC2 复核→签发→发布状态机，未签发禁止发布 |
| review_service.py | UC3 历史复盘、快照重算、误差导出 |
| api_main.py | FastAPI 接口层（自动生成 openAPI） |
| events/、data/ | 洪水数据与配置文件 |

3. 快速开始
bash
pip install -r requirements.txt
python db.py                 # 建表
python qc_service.py         # UC5 入库与质控
python param_service.py      # UC4 初始化参数方案
python forecast_service.py   # UC1 跑一次预报
python signoff_service.py    # UC2 签发与发布
python review_service.py     # UC3 复盘与可复现校验
python api_main.py           # 启动服务，访问 /docs
或一条命令：docker compose up，访问 http://localhost:8000/docs。

4. 模型结构（与一期一致）
降雨 → 三层蒸散发 → 蓄满产流 → 自由水蓄水库三水源划分 → 三水源线性水库汇流 → 马斯京根河道演算 → 出口断面流量。

5. 精度标准
甲级 DC ≥ 0.90，乙级 0.70~0.90，丙级 0.50~0.70。率定仅用 event1~3，event4 只做检验、不得回调参数。

6. 注意事项
模型对 W>WM、S>SM 自动截断，率定不发散。

RIM = PE·IM 直接进地表径流，不参与张力水平衡。

出口流量已含马斯京根演算（KE、X）。

数据校验器只报告不修改，修复方案须在报告中说明。
