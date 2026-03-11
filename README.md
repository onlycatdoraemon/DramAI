# 🎬 毕业项目 - 基于多智能体协同的交互式剧本演绎系统设计与实现

![Vue 3](https://img.shields.io/badge/Vue-3.4+-42b883?style=flat&logo=vue.js)
![Flask](https://img.shields.io/badge/Flask-3.0-000000?style=flat&logo=flask)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python)
![License](https://img.shields.io/badge/License-学习研究用途-yellow?style=flat)

一个集成 AI 剧本创作、AI对话、AI 绘图和 AI 配音功能的综合性创作平台(DramAI:drama-ai)。

## 📑 目录

- [项目简介](#项目简介)
- [功能特性](#功能特性)
- [界面预览](#界面预览)
- [环境要求](#环境要求)
- [安装步骤](#安装步骤)
- [运行项目](#运行项目)
- [集成详情](#集成详情)
- [默认账户](#默认账户)
- [项目结构](#项目结构)
- [API 接口](#api-接口)
- [常见问题](#常见问题)
- [开发说明](#开发说明)
- [许可证与致谢](#许可证与致谢)

## 📋 项目简介

本项目是一个基于 Vue 3 + Flask 的全栈 Web 应用，提供以下核心功能：

### 🎯 核心功能模块

| 模块 | 功能描述 |
|------|----------|
| **剧本专家** | AI 辅助剧本创作，支持对话式创作和剧本大纲生成 |
| **AI 绘图** | 集成 Stable Diffusion WebUI Forge，支持文生图、图生图 |
| **AI 配音** | 集成 GPT-SoVITS，支持文本转语音、语音合成 |
| **用户分析** | 用户使用统计、Token 用量分析、词云展示 |

## ✨ 功能特性

### 1. 剧本专家
- 💬 对话式 AI 助手，支持自然语言交互
- 📝 自动生成剧本大纲（标题、题材、背景、场景、故事节点等）
- 📚 对话历史管理，支持多对话切换
- 🔍 Markdown 格式输出，支持复制功能
- 💾 聊天记录持久化，支持历史记录查看

### 2. AI 绘图
- 🎨 完整集成 Stable Diffusion WebUI Forge
- 🖼️ 文生图（txt2img）、图生图（img2img）
- 🎭 支持 LoRA、ControlNet、Embeddings 等高级功能
- 📁 输出文件管理，支持文件夹分类浏览、多级目录递归
- 🔄 服务状态监控，支持启动/停止/重启控制
- 🖥️ 内嵌 WebUI 界面，支持新标签页打开

### 3. AI 配音
- 🎤 GPT-SoVITS 语音合成
- 😊 情感表达控制
- ⚡ 语速、音调调节
- 🎵 多音色选择
- 🔊 语音生成进度实时监控
- 📂 训练与推理服务管理

### 4. 用户分析
- 📊 用量统计分析（Token、对话数、角色数等）
- 📈 图表展示（折线图、饼图）
- ☁️ 词云生成（用户消息高频词）
- 👤 个人资料管理与头像上传

## 📸 界面预览

### 角色管理
#### 角色信息管理与配置
![角色管理](web_example/character.png)


### 对话管理
#### 对话历史管理与切换
![对话管理](web_example/conversation.png)

#### 对话生成
![对话管理](web_example/conversation_generate.png)

#### 对话语音生成
![对话管理](web_example/conversation_audio.png)


### AI工具箱
#### AI 剧本创作助手 - 支持对话式创作和剧本大纲生成
![AI工具箱-剧本创作](web_example/AItoolBox_chat.png)


#### AI 绘图界面(Stable Diffusion WebUI 集成 - 支持完整的 AI 绘图功能)
![AI工具箱-AI绘图](web_example/AItoolBox_paint.png)


#### AI 语音界面(GPT-SoVITS WebUI 集成 - 支持完整的 AI 语音功能)
![AI工具箱-AI语音](web_example/AItoolBox_voice.png)


### 用户设置
#### 系统设置与配置
![设置界面](web_example/setting.png)


### 用户资料
#### 用户个人信息管理
![用户资料](web_example/userprofile.png)

#### 用户使用统计
![用户使用统计](web_example/userprofile_information.png)


## 🖥️ 环境要求

### ⚠️ 功能须知
聊天部分无需显卡，但 **AI 生图** 和 **AI 语音** 功能需要显卡支持。建议在带有 GPU 的服务器上部署（如 Autodl 平台）。

### 基本环境要求
| 组件        | 版本要求     | 说明 |
|-----------|------------|------|
| Miniconda | 22.11.1+   | Python 环境管理 |
| Node.js   | 18.0.0+    | 前端构建工具 |
| npm       | 9.0.0+     | 前端依赖管理 |
| Python    | 3.10+      | 后端运行环境 |
| Git       | 最新版      | 代码版本管理 |

### GPU 要求（AI 功能）
| 功能 | 最低配置 | 推荐配置 |
|------|---------|---------|
| AI 绘图 | RTX 3060 12GB | RTX 4080+ 16GB |
| AI 配音 | RTX 3060 12GB | RTX 3090/4090 24GB |
| 训练 LoRA | RTX 4080 16GB | 多卡 A100 80GB |

## 📦 安装步骤

### 1. 克隆项目
```bash
git clone https://github.com/onlycatdoraemon/DramAI.git
cd DramAI-main
```

### 2. 后端配环境置
```bash
cd backend

conda create -n mac_play python=3.10 -y

conda activate mac_play
#建议pip下载源配置成华为源:
#pip config set global.index-url https://mirrors.huaweicloud.com/repository/pypi/simple
pip install -r requirements.txt
```

### 3. 前端环境配置
```bash
cd frontend
# 使用 npm 安装
npm install

# 或使用 cnpm 安装（推荐国内用户）
npm install -g cnpm --registry=https://registry.npmmirror.com
cnpm install
```

### 非核心功能（可选）
### 4. AI 绘图模块配置
#### 生成图片
将 `sd-webui-forge-aki-v1.0` 文件夹放置在与 `backend` 同级目录下，或克隆到项目目录：
```shell
# 如果尚未获取 sd-webui-forge-aki-v1.0
#【下载链接】：网盘：https://pan.quark.cn/s/4e9459b17c94
# 解压密码：bilibili-秋葉aaaki
#【报错解决】
# 遇到报错请前往启动器的 “疑难解答” 页面进行扫描
#【sd-webui-forge-aki-v1.0.7z】SHA1校验码：13C28DC6E5E19681F0A8FFCB5227DC336693CB28

# 环境配置（linux），但里面内嵌了window的python环境，而且我找不到github原下载源，就直接下载使用
cd sd-webui-forge-aki-v1.0
conda create -n webui python=3.11 -y
conda activate webui
pip install -r requirements_versions.txt
# 启动方式(建议先运行测试一下，本系统也是通过使用调用下面这条指令启动服务的)
python launch.py --listen --port 7860 --no-half --precision full --skip-prepare-environment
# 关于模型和vae之类的放置在sd-webui-forge-aki-v1.0/models下面各类型文件夹
# 关于sd-webui的详情使用参考页面的友情链接：https://www.bilibili.com/video/BV1Pv9xYWEej/
# 注：假如是在本地运行的访问http://localhost:7860/即可，假如是在服务器，需端口转接，启动代理后，才能访问http://localhost:7860/
```

#### lora训练
训练部分，也即是lora模型怎么来？参考如下，具体详情环境配置和使用参考下方github链接，本文只是做一定修正，有其他问题可以在issue交流
```bash
# lora训练下载（需修改打标文件和训练文件的sh文件）（未集成到系统中，单纯介绍lora的训练如何使用，方便后面调用webui生成而已，也算经验之谈）
git clone --recurse-submodules https://github.com/Akegarasu/lora-scripts
# 常用模型和Vae，请下载后将其放置在lora-scripts/sd-models下，里面有提示文件指引放置位置（假如后缀有main需自行修改）
https://www.autodl.art/m/sd-models
# 环境配置
cd lora-scripts
conda create -n lora python=3.11 -y
conda activate lora
bash install.bash
```

其中打标文件由于是使用HuggingFace下载预训练模型，但是autodl没vpn，故改成国内镜像站，具体需修改lora-scripts/tagger.sh,完整配置文件如下：
```sh
#!/bin/bash
# tagger script by @bdsqlsz
# ============= 添加这几行 =====================
# 设置Python路径，确保能正确找到所有模块
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
# 添加多个可能的路径
export PYTHONPATH="$SCRIPT_DIR:$SCRIPT_DIR/scripts:$SCRIPT_DIR/scripts/stable:$PYTHONPATH"
echo "PYTHONPATH设置为: $PYTHONPATH"

# ============= 添加HuggingFace镜像源设置 ==========
# 设置HuggingFace国内镜像源，解决下载问题
export HF_ENDPOINT=https://hf-mirror.com
export HF_HUB_ENABLE_HF_TRANSFER=1
echo "使用HuggingFace镜像源: $HF_ENDPOINT"
# ============================================

# Train data path
train_data_dir="./train/lower" # input images path | 图片输入路径
repo_id="SmilingWolf/wd-v1-4-swinv2-tagger-v2" # model repo id from huggingface |huggingface模型repoID
model_dir="/root/autodl-tmp/lora-scripts/sd-models" # model dir path | 本地模型文件夹路径
batch_size=12 # batch size in inference 批处理大小，越大越快
max_data_loader_n_workers=0 # enable image reading by DataLoader with this number of workers (faster) | 0最快
thresh=0.35 # concept thresh | 最小识别阈值
general_threshold=0.35 # general threshold | 总体识别阈值 
character_threshold=0.1 # character threshold | 人物姓名识别阈值
remove_underscore=0 # remove_underscore | 下划线转空格，1为开，0为关 
undesired_tags="" # no need tags | 排除标签
recursive=0 # search for images in subfolders recursively | 递归搜索下层文件夹，1为开，0为关
frequency_tags=0 # order by frequency tags | 从大到小按识别率排序标签，1为开，0为关

# ============= 添加ONNX支持 =============
use_onnx=1 # 使用ONNX格式，1为开，0为关
# =========================================

# ============= DO NOT MODIFY CONTENTS BELOW | 请勿修改下方内容 =====================

export HF_HOME="huggingface"
export TF_CPP_MIN_LOG_LEVEL=3
extArgs=()

# ============= 添加ONNX参数 =============
if [ "$use_onnx" -eq 1 ]; then
  extArgs+=( "--onnx" )
  echo "使用ONNX格式模型"
fi
# =========================================

if [ -n "$repo_id" ]; then
  extArgs+=( "--repo_id=$repo_id" )
fi

if [ -n "$model_dir" ]; then
  extArgs+=( "--model_dir=$model_dir" )
fi

if [[ $batch_size -ne 0 ]]; then
  extArgs+=( "--batch_size=$batch_size" )
fi

if [ -n "$max_data_loader_n_workers" ]; then
  extArgs+=( "--max_data_loader_n_workers=$max_data_loader_n_workers" )
fi

if [ -n "$general_threshold" ]; then
  extArgs+=( "--general_threshold=$general_threshold" )
fi

if [ -n "$character_threshold" ]; then
  extArgs+=( "--character_threshold=$character_threshold" )
fi

if [ "$remove_underscore" -eq 1 ]; then
  extArgs+=( "--remove_underscore" )
fi

if [ -n "$undesired_tags" ]; then
  extArgs+=( "--undesired_tags=$undesired_tags" )
fi

if [ "$recursive" -eq 1 ]; then
  extArgs+=( "--recursive" )
fi

if [ "$frequency_tags" -eq 1 ]; then
  extArgs+=( "--frequency_tags" )
fi

# ============= 检查并下载ONNX模型文件 =============
echo "检查ONNX模型文件..."

# 根据脚本，ONNX模式需要以下文件：
# 1. model.onnx
# 2. selected_tags.csv
# 这些文件会下载到 model_location = model_dir + repo_id（替换/为_）
MODEL_LOCATION="$model_dir/$(echo $repo_id | tr '/' '_')"

# 创建目录
mkdir -p "$MODEL_LOCATION"

# 检查文件是否存在
if [ ! -f "$MODEL_LOCATION/model.onnx" ] || [ ! -f "$MODEL_LOCATION/selected_tags.csv" ]; then
  echo "缺少ONNX模型文件，开始下载..."
  
  # 下载model.onnx
  echo "下载 model.onnx..."
  wget -q --show-progress -O "$MODEL_LOCATION/model.onnx" \
    "https://hf-mirror.com/SmilingWolf/wd-v1-4-swinv2-tagger-v2/resolve/main/model.onnx"
  
  # 下载selected_tags.csv
  echo "下载 selected_tags.csv..."
  wget -q --show-progress -O "$MODEL_LOCATION/selected_tags.csv" \
    "https://hf-mirror.com/SmilingWolf/wd-v1-4-swinv2-tagger-v2/resolve/main/selected_tags.csv"
    
  if [ $? -eq 0 ]; then
    echo "ONNX模型文件下载完成！"
  else
    echo "模型文件下载失败，请检查网络连接。"
    echo "您可以手动下载以下文件到 $MODEL_LOCATION 目录："
    echo "1. https://hf-mirror.com/SmilingWolf/wd-v1-4-swinv2-tagger-v2/resolve/main/model.onnx"
    echo "2. https://hf-mirror.com/SmilingWolf/wd-v1-4-swinv2-tagger-v2/resolve/main/selected_tags.csv"
  fi
else
  echo "ONNX模型文件已存在。"
fi

echo "开始运行标签生成..."

# run tagger
accelerate launch --num_cpu_threads_per_process=8 "./scripts/stable/finetune/tag_images_by_wd14_tagger.py" \
  $train_data_dir \
  --thresh=$thresh \
  --caption_extension .txt \
  ${extArgs[@]}
```

```shell
#在上述训练数据和环境配置好后即可启动Webui或者设置train.sh参数开始训练（当然要在lora环境下操作啊）
#启动sh脚本训练
conda activate lora
cd lora-scripts
bash train.sh

#启动webui式训练（访问http://localhost:28000/）：
bash run_gui.sh
#注：假如是在本地运行的访问http://localhost:28000/即可，假如是在服务器，需端口转接，启动代理后，才能访问http://localhost:28000/
```


### 5. AI语音环境配置
将语音库文件放置在与 `backend` 同级目录下。(或者详情安装方式参考GPT-SoVITS里面的README.md)
```shell
git clone https://github.com/RVC-Boss/GPT-SoVITS.git
conda create -n gpt python=3.10
conda activate gpt
bash install.sh --device <CU126|CU128|ROCM|CPU> --source <HF|HF-Mirror|ModelScope> [--download-uvr5]
#eg: bash install.sh --device CU128 --source HF-Mirror --download-uvr5

# 启动训练服务方式：
python webui.py zh_CN
# 接着访问端口http://localhost:9874/,假如是在服务器，需端口转接，启动代理后，才能访问http://localhost:9874/

#关于测试生成的文件是在GPT-SoVITS\GPT_SoVITS\inference_webui.py,命令行服务则是GPT-SoVITS\GPT_SoVITS\inference_cli.py

# 测试服务端口：http://localhost:9872/，完整使用教程参考：https://www.bilibili.com/video/BV1tsZKBCEjL/
```



## 🚀 运行项目

### 启动后端服务
```bash
cd backend
python app.py
```
后端服务将运行在：http://localhost:5000

### 启动前端开发服务器
```bash
cd frontend
npm run dev
```
前端服务将运行在：http://localhost:3000

### 集成详情
- 关于AI工具箱-AI绘图的文件输出路径为：sd-webui-forge-aki-v1.0\outputs（默认里面的文件为输出路径，如需修改请自行更改app.py） 
- 关于AI工具箱-AI语音的文件输出路径为：GPT-SoVITS\output（默认里面的文件为输出路径，如需修改请自行更改app.py） 
- 关于AI工具箱-AI语音训练的模型类型，我默认使用v2Pro模式，所以读取权重的方式也是默认在GPT-SoVITS\GPT_weights_v2Pro和GPT-SoVITS\SoVITS_weights_v2Pro（默认里面的文件为输出路径，如需修改请自行更改app.py）

### 关于Autodl的端口映射问题，这个是无法直接配置域名等的，只能通过ssh连接到本地去访问，要么使用下面的脚本，要么需下载AutoDL-SSH-Tools进行端口转接
```shell
#ssh -p 端口号 root@XXXX域名(ssh的连接里面看) -L 3000:localhost:3000 -L 5000:localhost:5000 -L 7860:localhost:7860 -L 9874:localhost:9874 -L 9872:localhost:9872

#AutoDL-SSH-Tools下载连接
https://autodl-public.ks3-cn-beijing.ksyuncs.com/tool/AutoDL-SSH-Tools.zip
```


### 其他配置
详细的前端和后端映射配置请参见：
- 前端：`frontend/vite.config.js`
- 后端：`backend/app.py`


## 📁 项目结构

```
DramAI/                           # 项目根目录
├── backend/                     # 后端服务 (Flask)
│   ├── app.py                   # 主应用入口
│   ├── agents.py                # AI Agent 核心逻辑
│   ├── auth.py                  # 用户认证模块
│   ├── models.py                # 数据库模型定义
│   ├── websocket.py             # WebSocket 实时通信
│   ├── config.yaml              # 配置文件
│   ├── requirements.txt         # Python 依赖
│   ├── gpt_sovits_train_output.log     # 训练日志
│   ├── gpt_sovits_inference_output.log # 推理日志
│   └── instance/                # SQLite 数据库存储
│
├── frontend/                    # 前端应用 (Vue 3 + Vite)
│   ├── src/
│   │   ├── App.vue              # 根组件
│   │   ├── main.js              # 入口文件
│   │   ├── style.css            # 全局样式
│   │   ├── views/               # 页面组件
│   │   │   ├── AIToolbox.vue    # AI 工具箱
│   │   │   ├── Characters.vue   # 角色管理
│   │   │   ├── Conversations.vue # 对话管理
│   │   │   ├── Login.vue        # 登录页面
│   │   │   ├── Register.vue     # 注册页面
│   │   │   ├── Settings.vue     # 系统设置
│   │   │   └── Main.vue         # 主界面
│   │   ├── components/          # 通用组件
│   │   │   ├── RainbowCatLoading.vue # 加载动画
│   │   │   └── UserProfile.vue  # 用户资料组件
│   │   ├── store/               # Pinia 状态管理
│   │   │   └── index.js
│   │   └── router               # Vue Router 配置
│   │       └── index.js
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js           # Vite 配置
│   └── node_modules/            # 依赖包
│
├── sd-webui-forge-aki-v1.0/     # Stable Diffusion WebUI Forge
│   ├── models/                  # AI 模型存放目录
│   │   ├── Stable-diffusion/    # 基础模型
│   │   ├── VAE/                 # VAE 模型
│   │   ├── Lora/                # LoRA 模型
│   │   ├── Embeddings/          # 提示词 embeddings
│   │   └── ControlNet/          # ControlNet 模型
│   ├── outputs/                 # AI 生成图片输出目录
│   ├── extensions/              # 扩展插件
│   ├── python/                  # 内置 Python 环境
│   └── launch.py                # 启动脚本
│
├── GPT-SoVITS/                  # GPT-SoVITS 语音合成
│   ├── GPT_weights_v2Pro/       # GPT 模型权重
│   ├── SoVITS_weights_v2Pro/   # SoVITS 模型权重
│   ├── output/                  # 生成的音频文件
│   ├── train/                   # 训练数据
│   └── webui.py                 # WebUI 入口
│
├── lora-scripts/                # LoRA 训练脚本 (可选)
├── web_example/                 # 界面示例图片
│   ├── character.png
│   ├── conversation.png
│   ├── AItoolBox_chat.png
│   ├── AItoolBox_paint.png
│   ├── setting.png
│   └── userprofile.png
│
└── README.md                    # 项目说明文档
```

## 🔧 常见问题

### 1. 前端依赖安装失败
```bash
# 清除缓存后重试
npm cache clean --force
npm install

# 或使用淘宝镜像
cnpm install
```

### 2. 后端服务启动失败
```bash
# 检查依赖是否完整安装
cd backend
pip install -r requirements.txt --upgrade

# 检查端口是否被占用
netstat -ano | findstr :5000
```

### 3. AI 绘图服务无法启动
- 确保 `sd-webui-forge-aki-v1.0` 文件夹存在且路径正确
- 检查 CUDA 环境是否配置正确
- 查看后端日志获取详细错误信息
- 是否创建了webui环境

### 3. AI 语音服务无法启动
- 确保 `GPT-SoVITS` 文件夹存在且路径正确
- 检查 CUDA 环境是否配置正确
- 查看后端日志获取详细错误信息
- 是否创建了gpt环境


## 📝 开发说明

### 技术栈
- **前端**：Vue 3 + Vite + Element Plus + Pinia
- **后端**：Flask + SQLAlchemy
- **AI 集成**：Stable Diffusion WebUI API

### API 接口
| 接口 | 方法 | 描述 |
|------|------|------|
| `/api/script/chat` | POST | 剧本专家对话 |
| `/api/script/outline` | POST | 生成剧本大纲 |
| `/api/sd-webui/status` | GET | 检查 SD 服务状态 |
| `/api/sd-webui/start` | POST | 启动 SD 服务 |
| `/api/sd-webui/stop` | POST | 停止 SD 服务 |
| `/api/sd-webui/outputs` | GET | 获取输出文件 |

## 📄 许可证与致谢

本项目仅供学习和研究使用。

### 致谢
- [秋葉 aaaki](https://www.bilibili.com/) - SD-Forge 整合包
- [Stable Diffusion WebUI Forge](https://github.com/lllyasviel/stable-diffusion-webui-forge)
- [GPT-SoVITS](https://github.com/RVC-Boss/GPT-SoVITS)
- [Vue.js](https://vuejs.org/)
- [Element Plus](https://element-plus.org/)
- [Flask](https://flask.palletsprojects.com/)

## 📧 联系方式

如有问题，请提交 Issue 或联系开发者。