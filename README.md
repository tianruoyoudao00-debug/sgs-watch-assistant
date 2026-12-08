# 三国杀观战助手

Windows 本机网页工具，面向《三国杀移动版》直播和视频：识别武将、查询技能，兼容斗地主、奇技斗地主和军争八人。

## 下载使用

在 [Releases](https://github.com/tianruoyoudao00-debug/sgs-watch-assistant/releases/latest) 下载 `SGSWatchAssistant-1.0.1-windows-x64.exe`，双击启动。无需安装 Python、OCR 或 FFmpeg，适用于 Windows 10/11 x64。

程序自动打开本机浏览器。输入 B 站直播间链接或数字房间号，点击“开始后台检测”。直接直播源检测在浏览器切后台、直播窗口最小化后仍可继续；程序退出、电脑休眠或网络中断时无法继续。平台可能调整公开直播接口，受限或未开播的房间无法连接。

右下角托盘图标可重新打开页面或退出程序。关掉网页不会结束后台检测；结束使用时请从托盘退出。

## 功能

- 自动寻找竖排名牌及武将卡框中的横排姓名，使用姓名索引过滤其他文字；连续两次确认，短暂漏识别保留至多 60 秒，可手动清空。
- 模式可手动选择，也可依据画面中的明确模式文字自动判断；证据不足时显示待确认。
- 奇技斗地主可独立查询额外技能；支持已收录的衍生技能和衍生牌说明。未收录内容会提示核对。
- 武将与技能说明纵向阅读，可放大；四个面板可拖动、缩放、固定和恢复布局。
- 也可打开本地截图/视频，或分享窗口。窗口分享可能在源窗口最小化时停帧。

识别结果、模式判断和图鉴收录均可能有误，请以本局牌面和官方最新说明为准。

## 隐私和联网

不需要填写个人 API Key，也不需要 B 站账号、Cookie 或登录。OCR 在本机运行，不向云端发送截图。直播连接请求 B 站的公开接口/CDN；图鉴首次查看或点击“更新”时请求移动版官网，部分补充说明来自 BWiki。联网服务会收到正常请求信息（如 IP、所查询的房间号或武将名）。

初始包只含公开姓名/技能名索引，不含个人运行记录或完整图鉴缓存。运行后图鉴缓存在 `%LOCALAPPDATA%\SGSWatchAssistant\generals.json`，布局存在浏览器本机存储。直播房间和采样帧仅保留在运行内存，退出即释放。无遥测、广告或自动上传日志。服务只监听 `127.0.0.1:18767`。

“更新”会重新获取当前查询的官网图鉴资料，不是软件升级。软件新版从 Releases 下载。

本次发布检查范围和独立运行结果见 [隐私检查记录](PRIVACY_REVIEW.md)。

## 源码运行与构建

开发者可在 Windows x64 / Python 3.10 环境执行：

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-build.txt
.venv\Scripts\python launcher.py
.venv\Scripts\python build.py
```

成品位于 `dist/`，支持 `--self-test --report test.json` 离线自检。`--data-dir` 可指定独立缓存目录；`--no-browser --no-tray --exit-after 30` 用于自动化检查。默认端口被占用时可用 `--port 18768`。

本项目未指定自有代码的开源许可；第三方组件各自的许可、模型来源及替换构建方式见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 和 `LICENSES/`。游戏名称和相关内容归各权利人所有，本项目非官方工具。
