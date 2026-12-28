[README.md](https://github.com/user-attachments/files/36931448/README.md)
# 校园网自动登录

面向中国矿业大学校园网的 Windows 桌面工具。支持门户登录、注销、注销后重登和联网检查。默认监测 `CUMT_Stu`，默认使用 Bilibili 首页验证外网连接。

## 下载与使用

1. 打开 [V1 Release]https://github.com/jetdick/campus-wifi-auto-login/releases/tag/CUMT   ,在 **Assets** 下载 `CUMT-STU-V1-windows.zip`。
2. 解压整个压缩包，保留 `校园网自动登录.exe` 和同级的 `_runtime` 目录。
3. 打开程序，填写校园网账号和密码，选择运营商，点击「保存配置」。
4. 连接校园网后点击「登录」。如需随 Windows 登录自动检查，勾选「开机监测校园网」。

程序使用 Microsoft Edge 或 Chrome 操作校园网门户。勾选「隐藏浏览器」可让自动操作在后台运行。

## 功能与行为

- 支持门户登录、注销、注销后重登、联网检查，以及打开校园网门户和自服务网站。
- 开机后被动监测校园网，默认监测 90 秒。检测到网卡异常时等待恢复。Windows 自动切换到其他 Wi-Fi 时提示切回，手动切换到其他 Wi-Fi 时结束监测。
- 认证前检查已有在线会话，确认联网后跳过重复登录。
- 支持通过自服务尝试注销本机在线记录。结果取决于站点处理情况，记录仍在时会报告注销未确认。

## 从源码构建

在 Windows 上使用 Python 3.13。在仓库根目录运行：

```powershell
python -m pip install pyinstaller==6.22.3
python -m PyInstaller --noconfirm netlogin_ui.spec
```

构建产物位于 `dist/netlogin_ui/`。分发时请一并保留 EXE 和 `_runtime` 目录。运行开机监测回归测试：

```powershell
python -B -X utf8 测试_被动监测.py
```

## 本机配置与日志

`netlogin_ui.json` 保存本机设置和登录凭据，密码字段采用 Base64 编码。运行日志保存在 `netlogin_ui.log`。请将这两个文件留在本机。

本项目为个人工具，使用时请遵守学校的网络使用规定。
