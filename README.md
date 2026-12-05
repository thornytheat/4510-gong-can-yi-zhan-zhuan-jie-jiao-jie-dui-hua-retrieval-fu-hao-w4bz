> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 共餐驿站转介交接对话检索

街区共餐驿站协作员处理跨街区共餐转介交接规程问答，从本地业务登记册得到仅包含经授权站点与交接窗条款的交接答复。区分发出站与接收站，校核交接截止时间，从当前允许的备忘中提取办理步骤并绑定原文段落。

## 本地操作

Python 3.11 标准库即可运行。命令输出 JSON。首次使用可以先跑包含一次状态变更的完整流程。

```sh
export PYTHONPATH=src
python3 -m mealhandoff demo --dirty
python3 -m unittest discover -s tests -v
```

`demo` 使用独立临时库。`--dirty` 接收无效条目、发布有效增量并重新读库，返回两次查询、变更单和旧回执结果。日常使用可保留状态并逐条提交。

```sh
python3 -m mealhandoff seed
python3 -m mealhandoff ask-handoff --file sample_data/request.json --use-sample-reader
python3 -m mealhandoff editions
```

## HTTP 服务

```sh
docker compose up --build -d
curl -fsS http://127.0.0.1:18209/healthz
curl -fsS http://127.0.0.1:18209/routes
docker compose exec -T app python3 -m mealhandoff demo --dirty
docker compose exec -T app python3 -m unittest discover -s tests -v
docker compose down
```

`POST /api/ask-handoff` 接收与 CLI 相同的查询 JSON。`/api/receipt/{id}` 回读证据。Compose 的 `register` 卷保留登记册与回执。变更动作、输入约束和访问凭据说明见 [接口与运行数据](docs/SPEC.md)。
