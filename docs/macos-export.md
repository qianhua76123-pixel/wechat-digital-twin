# macOS 微信数据导出

本项目的 macOS 导出层使用 `wx-cli`。它读取本机微信 4.x 的 SQLCipher
数据库，并将结果统一为后续清洗脚本需要的 JSON。聊天内容不会发送到网络。

## 1. 检查本机环境

```bash
sw_vers
uname -m
python3 --version
node --version
npm --version
```

桌面微信需要已经登录，并且本机确实同步过要分析的聊天记录。

## 2. 安装导出后端

```bash
npm install -g @jackwener/wx-cli
wx --version
```

如果 shell 找不到 `wx`，可查询 npm 全局前缀：

```bash
npm prefix -g
```

也可以在导出时通过 `--wx-command /absolute/path/to/wx` 指定路径。

## 3. 完全磁盘访问权限

打开：

```text
系统设置 → 隐私与安全性 → 完全磁盘访问权限
```

加入实际运行命令的终端，例如 Terminal、iTerm 或 IDE 自带终端。修改权限后彻底退出
并重新打开终端。

## 4. 微信签名与进程读取权限

现代 macOS 通常不允许普通进程直接读取微信内存。wx-cli 的完整步骤和已知副作用见：

- [macOS 权限与签名指南](https://github.com/jackwener/wx-cli/blob/main/docs/macos-permission-guide.md)

这一步可能需要对 `/Applications/WeChat.app` 做 ad-hoc 重签名。请注意：

- 微信的 code identity 会改变
- macOS 可能重新询问截图、相机、麦克风等权限
- 微信自动更新可能受影响
- 重新安装官方微信可恢复官方签名

本项目不会自动重签名、重置 TCC 或结束微信进程。

完成权限设置后：

```bash
cd /path/to/wechat-digital-twin
sudo wx init
wx sessions --json
```

部分 wx-cli 版本从当前工作目录读取或写入 `config.json` / `all_keys.json`。请固定初始化
目录；本项目已忽略根目录下这两个文件。如果需要从其他目录运行：

```bash
python3 scripts/export_chat.py --wx-workdir /path/used/for/wx-init
```

如果微信升级、重启后密钥失效或出现未知数据库分片：

```bash
sudo wx init --force
```

## 5. 导出并验证

```bash
python3 scripts/export_chat.py
```

先做一个小规模试跑：

```bash
python3 scripts/export_chat.py \
  --session-limit 5 \
  --message-limit 100 \
  --output-dir /tmp/wechat-digital-twin-smoke
```

查看索引：

```bash
python3 -m json.tool /tmp/wechat-digital-twin-smoke/_export_index.json
```

正式导出：

```bash
python3 scripts/export_chat.py \
  --session-limit 10000 \
  --message-limit 1000000
```

然后运行：

```bash
python3 scripts/clean_chat_data.py --contact "联系人备注名或 wxid"
python3 scripts/deep_analysis.py
```

清洗阶段只分析选中的一个私聊联系人，不会把其他联系人或群成员的表达混入数字分身。

## 6. 常见错误

### `task_for_pid`、权限拒绝或无法扫描密钥

- 确认使用的是获得完全磁盘访问权限的那个终端
- 确认微信正在运行并已经完全登录
- 按 wx-cli 指南处理签名
- 再执行 `sudo wx init --force`

### `wx-cli returned no sessions`

先独立验证：

```bash
wx sessions --json
wx daemon status
wx daemon logs --follow
```

### 群聊中自己的消息被识别成别人

导出器会从 wx-cli 初始化目录或 `~/.wx-cli/config.json` 读取 `your_wxid`。
如果该字段不存在：

```bash
python3 scripts/export_chat.py --self-wxid wxid_xxx
```

### 结果可能不完整

查看 `data/output/_export_index.json`：

- `failures`：导出失败的会话
- `session_meta`：会话 freshness 信息
- `history_meta`：每个会话的数据库分片和 freshness 信息

出现 `unknown_shards` 或 `possibly_stale` 时，重新运行：

```bash
sudo wx init --force
```

## 7. 数据安全

以下目录或文件都不应上传：

- `data/output/`
- `data/cleaned/`
- `~/.wx-cli/config.json`
- `~/.wx-cli/all_keys.json`
- `~/.wx-cli/cache/`
- wx-cli 初始化目录里的 `config.json` / `all_keys.json`

项目的 `.gitignore` 已忽略仓库内导出数据，但不能替代你对其他目录的权限管理和备份策略。
