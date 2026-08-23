# 语音约碰面

语音约碰面地点助手：对着网页说一句话，自动识别你和朋友的地址、算出中间位置，并在附近推荐真实碰面地点，最后用语音播报结果。

示例：「我在杭州东站，朋友在蒋村地铁站，在哪碰面合适？」→ 识别文字 → 提取两个地址 → 搜索中点附近咖啡店 → 语音播报推荐结果。

## 链路示意图

```mermaid
sequenceDiagram
    participant U as 用户浏览器
    participant F as React 前端 (5175)
    participant B as FastAPI 后端 (8003)
    participant ASR as 百炼 ASR
    participant LLM as DeepSeek
    participant MAP as 高德 Web API
    participant TTS as 百炼 TTS

    U->>F: 按住录音，松开结束
    F->>B: POST /upload (音频 webm)
    B-->>F: filename

    F->>B: POST /asr (音频)
    B->>ASR: qwen3-asr-flash
    ASR-->>B: 转写文本
    B-->>F: text

    F->>B: POST /extract (text)
    B->>LLM: deepseek-v4-flash
    LLM-->>B: address_a, address_b, category
    B-->>F: 三个槽位

    F->>B: POST /search (地址 + 类别)
    B->>MAP: 地理编码 ×2
    B->>B: 算中点（经纬度平均）
    B->>MAP: 周边 POI 搜索
    B-->>F: midpoint + Top3 地点

    F->>B: POST /finalize (中点 + 地点)
    B->>LLM: 生成播报语
    B->>TTS: qwen3-tts-flash / Cherry
    TTS-->>B: 音频
    B-->>F: reply_text + audio_base64

    F->>U: 展示结果 + 自动播报
```

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | React 18、Vite、Axios、`MediaRecorder` |
| 后端 | Python 3、FastAPI、Uvicorn、httpx、aiofiles |
| 语音识别 | 阿里百炼 ASR（`qwen3-asr-flash`） |
| 信息提取 / 播报语 | DeepSeek（`deepseek-v4-flash`） |
| 地图 | 高德 Web 服务 REST API（地理编码 + 周边搜索） |
| 语音合成 | 阿里百炼 TTS（`qwen3-tts-flash`，音色 Cherry） |

## 本地运行

### 1. 克隆仓库

```bash
git clone git@github.com:Lydia77SQ/AudioProject.git
cd AudioProject
```

### 2. 配置环境变量

```bash
cp backend/.env.example backend/.env
```

编辑 `backend/.env`，填入各 API Key（见下方变量说明）。

### 3. 启动后端（端口 8003）

**macOS / Linux**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8003
```

**Windows（PowerShell）**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload --port 8003
```

验证：浏览器打开 http://localhost:8003/health ，应返回 `{"status":"ok"}`。

### 4. 启动前端（端口 5175）

新开一个终端：

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 http://localhost:5175 ，按住录音按钮说话，松开后等待整条链路跑完。

## 环境变量（`backend/.env`）

仅列出变量名与占位符，**切勿将真实 Key 提交到 Git**。

```env
# 阿里百炼（ASR + TTS）
BAILIAN_API_KEY=your_bailian_api_key

# DeepSeek
DEEPSEEK_API_KEY=your_deepseek_api_key
DEEPSEEK_BASE_URL=https://api.deepseek.com

# 高德地图
AMAP_API_KEY=your_amap_api_key

# 模型名（可选，有默认值）
ASR_MODEL=qwen3-asr-flash
TTS_MODEL=qwen3-tts-flash
LLM_MODEL=deepseek-v4-flash

# 服务（可选）
BACKEND_PORT=8003
```

## 已知限制

- **录音格式**：浏览器默认录制 webm，需与百炼 ASR 支持的格式兼容；部分环境可能需转码。
- **地址解析**：口语化、模糊地址（如只说「东站」）可能导致高德地理编码失败或偏差。
- **搜索半径**：周边搜索默认 2000 米单次查询，未实现逐步扩圈；中点可能在非 POI 区域。
- **延迟**：上传 → ASR → LLM → 地图 → LLM → TTS 串行调用，完整流程通常需数秒至十余秒。
- **TTS 音频**：百炼返回临时 URL（约 24 小时有效），后端转 Base64 传给前端播放。
- **无用户系统**：无登录、无历史记录、无并发限流，不适合直接上生产。

## 下一步计划

- [ ] 周边搜索支持 500m 起步、无结果自动扩圈至 2000m
- [ ] Vite 代理 `/api` 到后端，统一前端请求路径
- [ ] 流水线合并为单一 `/meetup` 接口，减少前端多次往返
- [ ] 录音重试、步骤级 loading 与错误重试
- [ ] 球面中点、城市上下文提升地理编码准确率
- [ ] 部署文档（Docker / 云主机）与基础限流

## 项目结构

```
AudioProject/
├── backend/          # FastAPI 后端
│   ├── main.py       # 路由入口
│   ├── config.py     # 从 .env 读取配置
│   ├── services/     # ASR、提取、地图、播报、TTS
│   └── storage/      # 上传音频落盘（git 忽略）
├── frontend/         # React + Vite 前端
│   └── src/
│       ├── api/      # Axios 接口封装
│       └── hooks/    # 录音 Hook
└── README.md
```
