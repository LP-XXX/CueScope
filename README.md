# CueScope

CueScope 是一款 Windows 窗口文字监测工具。它定时对指定窗口区域进行本地 OCR 识别，按关键词与组合规则匹配文字内容，命中后通过本地提醒、飞书或 QQ 通知用户。适用于等待任务状态变化、关注特定消息关键词等场景。

## 功能

- **区域监测**：选定目标窗口并圈选区域，按 10–300 秒（默认 30 秒）间隔采样识别。
- **规则匹配**：支持逐行、指定文本块、微信聊天预设三种模式；可设置短语包含、整条相等、字符组合、任一/全部条件与排除项。
- **活动记录**：可查看每次识别的原文、命中结果与运行事件，便于核对规则是否生效。
- **多渠道通知**：本地记录与托盘提醒开箱即用；可另行配置飞书机器人或 QQ 机器人发送远程提醒（QQ 通知为 0.3.1 新增）。
- **本地识别**：OCR 在本机运行，识别文字、命中记录与保存的图片均存放在当前 Windows 用户的数据目录，不上传至任何服务器。

## 下载与安装

从 [Releases](https://github.com/LP-XXX/CueScope/releases) 下载最新版 `CueScope-0.3.1-win-x64.zip`（约 243 MiB），核对同页的 `.sha256` 校验文件后完整解压，运行 `CueScope.exe` 即可。便携包已包含 OCR 模型与运行环境，无需安装 Python。

使用要求：电脑保持唤醒且解锁，目标窗口保持展开。开始、恢复或重新校准后的第一帧仅建立基线，不触发提醒；采样间隔之间短暂出现的内容可能遗漏，重要场景请先用预览确认识别效果。各场景的验证结果见 [VALIDATION.md](VALIDATION.md)。

## 快速开始

1. 启动 CueScope，选择要监测的窗口并圈选文字区域。
2. 新建规则：选择模式，填写要匹配的短语与条件。
3. 在「活动记录」确认识别与命中正常；如需远程提醒，在设置中配置飞书或 QQ 机器人并发送测试消息验证。

详细步骤见 [QUICK_START.md](QUICK_START.md)，QQ 通知的配置方式见 [docs/QQ-NOTIFICATIONS.md](docs/QQ-NOTIFICATIONS.md)。

![CueScope 演示：目标窗口出现示例文字后，本机 OCR 读到原文并给出本地提醒](docs/media/cuescope-tasks.png)

> 上图使用人工生成的示例文字，识别原文与命中结果由本地 OCR 和短语规则实际产生。

## 开发

- 技术栈：Python 3.11、PySide6、本地 OCR；主程序与 Windows 采集组件使用独立的锁定环境。
- 源码安装、离线测试与提交规范见 [CONTRIBUTING.md](CONTRIBUTING.md)；发布流程见 [docs/RELEASING.md](docs/RELEASING.md)。
- 问题反馈请使用 [Issues](https://github.com/LP-XXX/CueScope/issues/new/choose)，并使用合成示例，勿附带真实标题、账号或凭据；安全问题请按 [SECURITY.md](SECURITY.md) 私下报告。

## 许可

代码与自绘图标使用 [MIT License](LICENSE)。模型、Qt、OCR 等第三方组件按各自条款分发，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
