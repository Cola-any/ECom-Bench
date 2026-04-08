## ECom-Bench适配说明

本文介绍本项目对ECom-Bench进行了哪些调整和设计。
参考特征：用户模拟，角色驱动，多轮对话，多模态理解，工具调用

## 1. 项目架构

**API使用**：项目有三处需要用到API：用户模拟User LLM，智能助手Agent，视觉MCP tool

**项目基本逻辑**：先由User LLM和Agent按预设的多轮对话意图进行交互，记录过程中双方的交互内容/轨迹（Agent生成的代码也其中）。多轮交互结束之后，根据记录的交互内容/轨迹计算Agent的得分，比如提取代码，运行并判别通过率。

**项目目录结构**：
```text
.
├── agent                           # 智能助手Agent的主要目录      
│   ├── agents_list                 # 三类Agent的实现
│   ├── servers                     # MCP工具定义与服务
│   └── __init__.py           
├── api_test                        # 简单的API测试脚本，用来测API可达，服务正常
│   ├── deepseek_test.py
│   ├── glm_api_test.py
│   └── glm_test.py
├── envs                            # 多轮对话的benchmar主要目录
│   ├── story
│   │   ├── data                    # 原ECom-Bench的数据库目录
│   │   ├── image                   # 电路图存放路径
│   │   ├── scripts_for_execution   # Agent生成的代码解析为py文件后的存放路径
│   │   ├── session                 # 记录的多轮交互轨迹
│   │   ├── env.py                  # 最关键的文件：多轮交互的主要逻辑实现
│   │   ├── extract_scripts.py      # 从交互轨迹提取py代码
│   │   ├── tasks.py                # benchmark case的存放位置，多轮交互预设意图
│   │   ├── wiki.md                 # User LLM的profile
│   │   └── wiki.py
│   ├── base.py
│   └── __init__.py
├── results                         # 轨迹保存和得分记录
│   └── user-*--1_0403085827.json
├── user                            # User LLM的实现目录
│   ├── __init__.py
│   ├── memory.py
│   └── user.py                     # 三类User LLM实现
├── wikis
│   ├── agent_wiki.md               # Agent的profile
│   └── __init__.py
├── LICENSE
├── main.py                         # 启动文件
├── push2git.sh                     # 一键代码推送
├── README_CN.md
├── README.md
├── requirements.txt
├── results2metrics.py
├── run.py                          # 参数配置文件
├── run.sh                          # 启动脚本
└── utils.py                        # 一些关键数据结构的定义
```

## 2.一键运行
- 环境安装：
```bash
# 必须是python3.12，有个依赖要求python版本大于等于3.12
conda create -y -n edabench python=3.12
```
- 一键运行：
```bash
conda activate edabench
bash run.sh
# 可以在终端看到双方的对话内容，Tools的调用内容
```

## 3.适配说明
### 3.1 MCP工具
MCP server从之前的电商tools调整成四个mcp tools（包括多模态）
具体见文件：`./agent/servers/offline/server.py`
### 3.2 用户模拟
调整电商顾客角色为电子电路设计工程师
具体见文件：`./envs/story/wiki.md`
### 3.3 电路 Agent
调整电商客服Agent为电路智能助手Agent。
具体见文件：`./wikis/agent_wiki.md`
### 3.4 多轮对话任务样例
构建一个多模态的多轮对话的任务样例，其中包括了Persona Driven的性格/行为特征，多轮对话的意图构建，以及一些验证信息的构建。
具体见文件：`./envs/story/tasks.py`
### 3.5 交互轨迹记录
将双方的交互内容（只有模型的回复，命名为session），以及模型详细的工具调用信息（包括思考和详细的工具调用信息，命名为detailed session），保存至`./envs/story/session`目录。可以到该目录下查看例子
具体见文件：`./envs/story/env.py` 
### 3.6 代码提取与分数计算
提取交互轨迹中Agent生成的代码，保存为py文件到`./envs/story/scripts_for_execution`
通过task中定义的正确交互过程应该出现的关键词，评测Agent交互的中间轮次的回答正确性
具体见文件：`./envs/story/env.py`    120行左右
### 3.7 Agent评测维度
从代码生成场景出发，借鉴EcomBench的三点评测维度（数据库状态，工具调用集合，关键词），把评测设计为下面几个维度，具体见`./envs/story/env.py`：
detail_reward = {
        'check': 0,                     # 代码的check测试是否通过（同EDA-Eval-Benchmark）
        'schmatic': schmatic,           # 导出电路png图像验证是否通过（同EDA-Multimodal）
        'keywords': keyword_test,       # 关键标记诊断是否通过（为诊断多轮对话设计，见4.1）
        'time': reward_time,
    }

## 4.TODO
### 4.1 分数计算
交互轨迹保存之后，需要从对话轨迹中计算Agent表现分数。这部分待规划和设计，比如包括：
  - 1、**生成代码的正确性**。从对话轨迹提取Agent最终生成的代码，进行实测运行测试（如HumanEval的assert类型的check判别，或者电路图导出为图像用视觉大模型判别）。
  - 2、**多轮交互过程的正确性**。前一点的评测只关注Agent最终生成的代码，但没有对多轮对话过程中Agent的一些回答进行评测。需要设计与多轮对话过程相关联的评测。这部分目前实现的是，通过判断交互内容中是否出现了一些预定义的关键词来判断。
    - 比如，多轮交互有个问题是让Agent识别元器件的命名，正确答案是M0,M1,M2,M3。依次判断交互轨迹中是否有这些关键词，有则识别正确，无则识别错误。
    - 比如，多轮交互让User LLM提问图中有几个元器件，并且提示User LLM如果Agent回复4个（正确答案），则在下轮对话中嵌入一个关键标记number_count_correct。让User LLM来解析Agent的回答，并且不影响正常交互。最后直接判断交互轨迹中有无number_count_correct就能自动化判别。
### 4.2 多轮交互优化
用户模拟的profile需要进一步优化。
- 目前，观察对话轨迹，当Agent回复不如意时（比如图像识别失败），User LLM的下一次回复可能不按预设的意图进行，导致多轮对话过程出现一些中间的无关的交互轮次。
- 此外，如果Agent前后回复不一致时，比如之前的图像识别结果和当前图像识别的结果不一致，User LLM会对其进行纠正，这部分可能是不需要的。
### 4.3 扩展更多Cases
当前`./envs/story/tasks.py`只有一个多模态任务样例，该任务样例完全建立在需要多模态输入的基础上。扩展：
  - 更多的纯文本任务实例需要构建，以多轮对话的形式
  - 构造多模态输入只是助力信息，而不是必要信息的多模态样例。

### 讨论：
关于如何评测多轮对话过程中，Agent回复的准确性-
- **问题**：对话过程往往是自然语言进行的，Agent的回答难以自动化提取。比如用户问当前电路图有多少个元器件，Agent回复的有一大段描述，难以自动化提取个数这个关键信息。
- **解决**：在对用户模拟的prompt中告知他正确回答是4个，如果Agent输出4个，则让user LLM在下一轮会话里嵌入关键字number_count_correct，这样一来，直接自动化判断number_count_correct是否存在于会话轨迹，就能判断这个问题Agent回复正确没有。其他问答也能这样，本质上是利用user LLM进行模型诊断，并转换成方便自动化提取的格式。
- **优点**：1. 不用做 NER/信息抽取，避免抽取错误。2. 不破坏对话流畅性，标记可以藏在回复里。 3. 多轮内可连续诊断，每一轮都能打标签。
