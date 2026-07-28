# 蒸馏前女友

> 从一个指定微信联系人的私聊记录中提炼语言风格、思考方式和表达习惯，制作 TA 的数字分身。

项目名叫“蒸馏前女友”，但目标联系人可以是任何微信私聊联系人。生成结果是基于历史文本的
风格模拟，不代表联系人的真实身份、当前想法或授权。

## 支持情况

| 平台 | 默认导出后端 | 状态 |
|---|---|---|
| macOS（Apple Silicon / Intel） | [wx-cli](https://github.com/jackwener/wx-cli) | 支持 |
| Windows | [wx-cli](https://github.com/jackwener/wx-cli) | 支持 |
| Windows 旧环境 | PyWxDump `wxdump` | 仅作为显式兼容后端 |

导出、解密、清洗和分析全部在本机进行，不会主动上传聊天数据。

处理链路：

```text
微信本地加密数据库
  → wx-cli 解密/读取
  → export_chat.py 统一为项目 JSON
  → clean_chat_data.py 选择联系人并构造“我说 → TA 回复”对话对
  → deep_analysis.py 统计分析
  → distill-ex-girlfriend.skill
```

## 环境要求

- Python 3.9+
- 已登录的桌面微信 4.x
- Node.js/npm（用于安装 wx-cli）
- 只处理你本人有权访问的聊天数据

Python 清洗和分析部分只使用标准库：

```bash
python3 -m pip install -r requirements.txt
```

## macOS 快速开始

### 1. 安装 wx-cli

```bash
npm install -g @jackwener/wx-cli
wx --version
```

### 2. 授权与初始化

1. 在“系统设置 → 隐私与安全性 → 完全磁盘访问权限”中加入你使用的终端。
2. 保持微信运行并已经登录。
3. 按 [wx-cli macOS 权限与签名指南](https://github.com/jackwener/wx-cli/blob/main/docs/macos-permission-guide.md) 完成初始化。
4. 在一个固定目录中执行初始化。建议直接在本项目根目录执行：

```bash
cd /path/to/wechat-digital-twin
sudo wx init
wx sessions
```

wx-cli 的部分版本会在初始化时把 `config.json` 和 `all_keys.json` 写入当时的工作目录。
本项目已经在 `.gitignore` 中忽略这两个敏感文件。此后应从同一目录运行导出，或使用
`--wx-workdir` 显式指向初始化目录。

macOS 读取微信进程内存时可能需要对 `/Applications/WeChat.app` 做 ad-hoc
重签名。重签名会改变 App 的 code identity，可能让系统重新询问截图、麦克风等权限，
也可能影响自动更新。本项目不会自动执行重签名；请先阅读上面的指南。要恢复官方签名，
重新安装官方微信即可。

更完整的 macOS 排错说明见 [docs/macos-export.md](docs/macos-export.md)。

### 3. 导出

```bash
python3 scripts/export_chat.py
```

默认会：

- 自动使用 `wx-cli`
- 导出私聊和群聊，跳过公众号及折叠聚合入口
- 从 wx-cli 初始化目录（也兼容 `~/.wx-cli/`）读取你自己的 wxid
- 将每个会话写为 `data/output/*.json`
- 写入 `data/output/_export_index.json`
- 按时间正序统一消息字段，供后续脚本直接消费

常用参数：

```bash
# 自定义输出目录
python3 scripts/export_chat.py --output-dir /path/to/output

# config 中没有自己的 wxid 时显式指定，保证群聊中能识别“我”
python3 scripts/export_chat.py --self-wxid wxid_xxx

# 调整每个会话的消息上限
python3 scripts/export_chat.py --message-limit 2000000

# 也导出公众号和折叠聚合入口
python3 scripts/export_chat.py --include-system-chats

# wx 不在 PATH 时传可执行文件
python3 scripts/export_chat.py --wx-command /absolute/path/to/wx

# wx init 是在另一个目录执行的
python3 scripts/export_chat.py --wx-workdir /path/used/for/wx-init
```

## Windows 快速开始

以管理员身份打开 PowerShell：

```powershell
npm install -g @jackwener/wx-cli
wx init
wx sessions
python scripts/export_chat.py
```

旧版 PyWxDump 仍可显式调用：

```powershell
python scripts/export_chat.py --backend wxdump
```

注意：当前 PyWxDump 已废弃 `wxdump all`，因此它不再是默认方案；只有已有兼容版本
和既有流程的用户才应使用这个后端。

## 制作指定联系人的数字分身

### Step 2：选择并清洗联系人

```bash
# 可使用备注名、昵称、会话名或 wxid
python3 scripts/clean_chat_data.py --contact "联系人备注名"
```

脚本只选择私聊。若有同名联系人，会提示改用唯一的 wxid。

生成：

- `data/cleaned/contact_messages.txt`：目标联系人发送的文本消息
- `data/cleaned/conversation_pairs.jsonl`：我说 → TA 回复
- `data/cleaned/contact_style_profile.json`：目标联系人的标点、表情、长度等统计
- `data/cleaned/distillation_input.md`：供 LLM 生成联系人数字分身的原始材料

清洗脚本会优先读取 `_export_index.json`，因此重复导出后，目录里的旧 JSON 不会混入
本次分析。只会分析通过 `--contact` 选中的一个私聊联系人。

### Step 3：深度统计

```bash
python3 scripts/deep_analysis.py
```

生成 `data/cleaned/deep_analysis.json`。

### Step 4：生成和安装 skill

根据 `deep_analysis.json`、`contact_style_profile.json` 和
`distillation_input.md` 填写：

```text
skill/distill-ex-girlfriend.skill/SKILL.md
```

安装：

```bash
# macOS / Linux
cp -r skill/distill-ex-girlfriend.skill ~/.claude/skills/distill-ex-girlfriend.skill

# Windows
xcopy /E /I "skill\distill-ex-girlfriend.skill" "%USERPROFILE%\.claude\skills\distill-ex-girlfriend.skill"
```

## 项目结构

```text
wechat-digital-twin/
├── scripts/
│   ├── export_chat.py          # macOS / Windows 统一导出
│   ├── clean_chat_data.py      # 清洗与对话对构造
│   └── deep_analysis.py        # 统计分析
├── tests/                      # 导出适配与回归测试
├── skill/
│   └── distill-ex-girlfriend.skill/
├── data/
│   ├── output/
│   └── cleaned/
└── docs/
    ├── macos-export.md
    └── agent-guide.md
```

## 常见问题

### `wx-cli is not installed or is not on PATH`

```bash
npm install -g @jackwener/wx-cli
npm prefix -g
```

确认 npm 的全局 `bin` 目录在 `PATH` 中，或使用 `--wx-command` 传绝对路径。

### `wx sessions` 没有数据

- 确认桌面微信已登录并保持运行
- 确认终端有完全磁盘访问权限
- 执行 `sudo wx init --force`
- 查看 `wx daemon logs --follow`

### 导出的群聊中没有识别出自己的消息

```bash
python3 scripts/export_chat.py --self-wxid wxid_xxx
```

### 微信升级后导出失败或消息似乎不完整

```bash
sudo wx init --force
wx history "一个已知会话" --json -n 20
```

`_export_index.json` 中会保留 wx-cli 返回的 freshness 元数据和失败会话，便于排查。

## 隐私与免责声明

- `data/output/`、`data/cleaned/`、wx-cli 初始化目录和 `~/.wx-cli/`
  都可能包含敏感数据
- 不要提交聊天 JSON、解密缓存、`config.json` 或 `all_keys.json`
- 本工具仅用于个人数据备份、研究及你有权访问的数据
- 制作或使用他人的数字分身前，应取得适当授权并明确告知这是 AI 模拟
- 请遵守适用法律、平台条款并尊重聊天参与者隐私

## License

MIT
