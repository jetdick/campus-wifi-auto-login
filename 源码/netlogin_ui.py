# -*- coding: utf-8 -*-
"""
校园网自动登录   netlogin_ui.py   v4.3
========================================================================
与旧版（爬后台接口）的根本区别
------------------------------------------------------------------------
  旧版 = 后台拼 HTTP 请求直接打认证接口
        → 服务器说「认证成功」就当成功 → 于是「提示连接成功，实际没网」
  本版 = 真的打开 Edge 浏览器，真的把网页显示出来，
        真的在输入框里逐字敲进学号/密码，真的用鼠标点「登录」按钮，
        最后真的再打开一个外网站点，用「能不能打开」来判定成败。

判定成败的唯一标准：外网站点真的打开了（并报告打开耗时）。
门户说什么、接口返回什么，都不作为成功依据。

★★★ 2026-10-11 v4.3：「登录」改为纯净流程，去掉自动注销/自动跳转
------------------------------------------------------------------------
  用户反馈：开机没自动打开程序；手动打开后点「登录」没登上，自服务也登不上，
  但点「注销」能成功打开自服务并自动注销，再点「登录」才成功。

  结论：旧 connect() 里的「聪明逻辑」在用户机器上帮倒忙 —— 它遇到 stale
  （门户说在线但外网不通）会自动去自服务踢下线再重登，失败还自动跳自服务，
  这些副作用与用户手动操作叠加，反而导致「点登录失败、先注销再登录才成功」。

  改法：新增 CampusNet.simple_connect()，「登录」按钮改调它 —— 只做四步：
    ① 打开登录页 → ② 输入账号密码 → ③ 点登录 → ④ 验证登录后能否上网，
  返回「是否登录成功 + 登录后有无连接」。不做任何自动注销、不自动跳自服务、
  不自动重试。是否成功一律由「登录后真实外网能不能打开」来定。
  （旧的 connect() 保留，供 --connect 与开机自启动使用，行为不变。）

  顺带按用户要求，把界面里「真浏览器 / 真输入 / 真点击 / 逐字 / 真网站」等
  无意义的描述性措辞全部去掉，换成简洁中性的说法。

★★★ 2026-10-11 v4.2 修复：搬走文件夹后「是否指向本程序」会谎报
------------------------------------------------------------------------
  用户问「怎么把这个程序挪到别的电脑」。顺着这个问题实测，抓到一个真 bug：

    autostart_status() 里的 points_here 原先只比**文件名**：
        os.path.basename(exe).lower() in cur.lower()
    于是把文件夹从 A 盘搬到 B 盘、或者整个拷到另一台电脑之后，
    注册表里那条老命令仍含同样的文件名「校园网自动登录.exe」
    → 照样显示「是否指向本程序：是」。

    而这句提示恰恰是搬家之后最需要看的东西 —— 要据此决定是否重设开机自启动。
    谎报成「是」，到了新电脑开机就不会自动登网，而且完全看不出来。

  改法：新增 _norm_cmdline()，把两条命令都规范化（去引号、统一斜杠方向与
  大小写、压缩空白）之后**比整条命令行**。目录不同就不再相等。

  顺带两处：界面底部那行提示在「不是本程序」时改成橙色 UI_WARN，
  并在文案里直接给出修法（把右边的开关「取消」再勾一次）。

★★★ 2026-10-11 v4.1 新增：开机自启动
------------------------------------------------------------------------
  用户要求「添加开机自启动功能」。

  实现方式：往**当前用户**的注册表 Run 项写一条命令（HKCU，**不需要管理员**），
  Windows 在开机登录后会自动拉起它：

        "C:\\...\\校园网自动登录.exe" --autostart

  这个 --autostart 分支专门为「没人看着」设计，和人工点「登录」的区别只有三处：

    ① 先跑两个**不开浏览器**的轻量探针，能提前退出的就提前退出：
       · 外网已经通了吗？        通了 → 立刻退出（连浏览器都不启动）
       · 校园网门户连得上吗？    连不上 → 说明不在校园网（在家/在别处）→ 安静跳过
       （没有这两道闸，在家每次开机都会白折腾一轮，还可能弹出一个登录页）
    ② 全程 headless —— 不显示任何浏览器窗口，屏幕上什么都不弹。
    ③ 收尾**一律**把浏览器进程连根收掉（没人看着，不能留窗口、不能占调试端口）。

  登录本身调的是同一个 connect()，判定标准也完全相同（真打开外网才算成功）。
  ★ 2026-12-14（用户要求「全程完全隐藏」）：删掉了「失败时用可见窗口打开登录页」
    那条路（原 autostart_show_on_fail）。开机自启**永远**无头：失败就安静退出，
    屏幕上不会出现任何窗口。

★★★ 2026-10-12 v4.5：删掉开机流程里的冗余探测 + 修输入框叠加垃圾值
------------------------------------------------------------------------
  用户要求「把这个冗余的过程删除，尽量提高开机时间」。

  【一】开机流程里被删掉的三段"重复劳动"（实测这一趟共 35 秒）

    旧流程在**已经确凿知道"外网被 AC 拦了"**的前提下，还要开浏览器把同一件事
    再问三遍（对照 10:59:46→11:00:21 的真实日志）：

      · resolve_state()  开百度、干等 15.48 秒超时        → 才知道"没打开"
      · wait_for_login_page()  再等 6 秒                 → 才知道"没被拦"
      · discover_login_query()  用浏览器探两次外网        → 才拿到 AC 参数

    而这三件事，**窗口外那次轻量探针早就答完了**：它发出外网请求、被 AC 302 到
    门户，那个跳转地址本身就是 AC 自己给的登录页地址（带着 wlanuserip /
    wlanacname / mac）。所以 v4.5 让探针把证据带回来（quick_online(evidence=…)），
    开机流程据此直接上真实登录页：

        开真实登录页 → 填账号密码 → 点登录 → 等门户结果 → 外网复核

    新增 CampusNet.fast_login() 走这条最短路径；拿不到确凿证据时**原样回退**
    到 connect()，一点可靠性都不牺牲。同时 autostart_delay 10→3 秒
    （有了证据时进一步降到 autostart_fast_delay=1 秒）。

  【二】修掉「输入框叠加垃圾值 → 门户回『账号不存在』」（10:57:5x 日志实证）

    · Page._hard_clear()：清空后**回读确认**清干净了；不干净就用 JS 兜底清空。
      旧代码发完 Ctrl+A/Delete 就当清好了 —— 页面没就绪时这些键会被丢掉，
      于是"重试"变成在残留之上接着输，实测回读出现 23 / 28 字符的叠加值。
    · Page.type_text()：回读不符时**先等 0.35 秒复核一次**再判失败
      （最后几个键事件还在路上，读早了会误判成"没写进去"→ 重打 → 叠加）。
    · CampusNet._type_checked()：最终仍不符就**明确失败**，绝不把垃圾账号提交给门户。
      旧写法回读不符只打印一行 ⚠、照旧点「登录」，日志里还写着 ✓ —— 这才是
      用户报的"点登录没成功"的真凶之一。
    · CampusNet.wait_login_form_ready()：等"表单元素真的出现"（通常 <0.5 秒）
      取代几处写死的 sleep 1.2 / 1.5 秒 —— 又快过它，又堵住"窗体没渲染齐就开始输入"。

  开关三处都能动：界面上的勾选框 / 命令行 --enable-startup / --disable-startup，
  查看状态用 --startup-status；想手动跑一次开机流程用 --autostart（见第八节）。

★★★ 2026-10-11 v4.0 改版（本版只动界面与两处判定，自动化链路一律不变）
------------------------------------------------------------------------
  用户这次提了 8 条，逐条对应到实现：

    ① 界面做好看一点
       → run_gui() 全部重写：顶部深蓝标题条（含校徽）、白卡片分区、
         扁平化按钮带悬停变色、状态卡带一条随结论变色的竖色条、
         日志按 ✓/✗/⚠ 自动着色。
    ② 日志窗口做小一点
       → 日志区固定高度从 20 行降到 8 行（窗口整体从 880x640 变成 920x620），
         需要细看时用「打开日志文件」看完整 netlogin_ui.log。
    ③ 密码可显示 / 可隐藏
       → 密码框右侧一个「显示 / 隐藏」切换按钮（tk.Entry 的 show 属性切换）。
    ④ 删掉「页面自检」按钮
       → GUI 上不再有该按钮（方法 CampusNet.selftest() 与命令行 --selftest
         保留，只读自检在排障时仍有价值，但不再占界面）。
    ⑤ 检查状态时「连不到其它网站」要显示「无连接」
       → CampusNet.check() 改为返回结论字典；外网实测打不开时，
         界面大字直接显示【❌ 无连接】，不再只含糊地说「外网不可访问」。
    ⑥ 「自服务」按钮改叫「打开自服务网站」
       → 只改文案，行为不变（打开自服务并尽量自动登录，页面留给人工处置）。
    ⑦ 程序名改为「校园网自动登录」
       → APP_TITLE = "校园网自动登录"（不再带"真浏览器点击版 v3.x"后缀），
         版本号移到标题条右上角的 APP_VERSION。
    ⑧ 图标改成中国矿业大学校徽
       → 取官网 favicon（302x302 圆形校徽 PNG）转成 7 尺寸 .ico，
         PyInstaller --icon 用；窗口标题栏/任务栏用内嵌 base64 PNG，
         搬到哪都不会丢图标（见下面 EMBLEM_* 常量）。

  ★ 前几版（v3.7 打包 / v3.8~3.9 收尾关页）的说明保留在下方各节，未改动。

★★★ 2026-10-11 收尾策略：验证成功后**自动关掉「验证网站」那一页**
------------------------------------------------------------------------
  用户要求"验证成功后自动把验证网站关闭"；随后又明确了
  「浏览器活动是我在用」—— 所以分寸必须是**只关我们那一页，绝不碰用户的浏览器**：

    默认（温和档）  只关掉**本程序自己打开的标签页**（DevTools /json/close，
                    按我们自己的 target id）。那个窗口里若还有用户的标签页，
                    一个都不动；若那窗口就我们这一页，Edge 自己收掉空窗口
                    （浏览器行为，全程**不 taskkill 任何进程**）。
                    补一刀：关完若整个浏览器**一页不剩**（空壳，无头模式下必然如此），
                    才顺手把那个空壳进程也收掉 —— 里面已无任何内容可丢。
    失败 / 未确认   什么都不关 —— 上面可能正开着真实登录页或自服务页，供人工接管。
    keep_browser=true            调试档：什么都不关。
    close_browser_on_success=true 激进档：连浏览器进程一起结束（只认 Edge/Chrome
                    的镜像名）。会关掉用户自己开的页面，仅建议无人值守时开。
  统一入口：CampusNet.finish(keep_open=…)

流程 A：直接连接（--connect，用于「现在没网，帮我登上」）
------------------------------------------------------------------------
  1. 打开外网站点 → 被校园网拦截 → 登录页自动跳出
     （跳出到的是 http://10.2.5.251/a79.htm?wlanuserip=…&wlanacname=…&mac=…）
  2. 在真实输入框里逐字键入 学号 / 密码，选定 运营商（下拉框）
  3. 真实鼠标点击网页上的「登录」按钮
  4. 读门户自己的结果页（认证成功页 / 信息页）
  5. 等过注销宽限期 → 打开外网站点并计时：打得开 = 成功
  6. 失败 → 走**自服务**把本机踢下线（见下面「注销方式」）→ 重新登录
  7. 两次都不成功 → 停在自服务界面，可人工处置
  8. 成功 → 自动关掉「验证网站」那一页

流程 B：注销后重登（--relogin，用于「注销完就登不回去了」）
------------------------------------------------------------------------
  1. 走**自服务**把本机踢下线（见下面「注销方式」）
  2. ★ 立刻打开**真实登录页** a79.htm?wlanuserip=…&wlanacname=…&mac=…
  3. 逐字输入账号密码 → 真点「登录」
  4. 读门户结果页 → 等过宽限期 → 实测外网 + 报耗时
  5. 失败 → 再走一轮（注销 + 登录）
  6. 两轮都失败 → 停在自服务界面，可人工处置
  7. 成功 → 自动关掉「验证网站」那一页；失败 → 保留（上面已留真实登录页）

  ★ 这条流程刻意【不先打开外网站点】：注销的一瞬间外网正是断的，
    那时去开外网会干等几十秒。门户在校园网内永远可达，用它当入口最稳。

★★★ 2026-10-11 改版：注销**不再点门户的「注 销」按钮**，改走自服务强制下线
------------------------------------------------------------------------
  实测（12:39 那次日志）门户注销**点了没用**：
    鼠标点中 input[name=logout]「注 销」@ (1063,331)          ← 点到了
    Boxy 确认框的「确认」也点中了  boxy-btn1 @ (785,532)      ← 也点到了
    可紧接着探外网 —— 「这次没被拦（直接打开了外网）」         ← 会话根本没断
  而 12:39 那次在此之前，门户判定是 loggedin（真在线）。
  结论：门户那个按钮在这套 Dr.COM + 华三 BRAS 上踢不掉会话。

  于是改成走自服务 http://202.119.196.6:8080/Self ：
    ① 用**与校园网相同的账号密码**登录（自服务登录页的验证码区块默认是
       class="form-group hide"，首次登录不需要；表里另有 foo/bar 两个 honeypot
       字段，必须保持为空）
    ② 进「在线信息」表 → 找出 **IP = 本机** 的那一行
    ③ 真实鼠标点击该行的「注销」（它是 <a href="javascript:;">，点击靠 JS 绑定，
       所以只能真点，改 href 跳转没用）
    ④ 复验：重开自服务看本机记录是否消失；若页面已不可达 → 再用门户交叉印证
       （注销成功后门户首页应回到【上网登录页】），双向印证才判成功，否则如实报「未确认」
  找不到 IP 匹配的行 = 本来就不在线，直接算已断开。
  （旧的门户注销实现保留为 do_logout_portal_legacy()，仅供查考，不再被调用。）

  ★ v3.5 补修一处「假注销」：旧版在开头拿门户的状态判词当闸门
    （门户说不在线 → 直接 return True，自服务一步都不走）。而门户恰好在
    "假成功半在线"状态下会误判（首页给「页面已失效」→ sniff 返回 expired）
    → 于是"注销完成"但记录还在、网照样通。现在门户判词**只打印、不拦截**，
    一律以自服务「在线信息」表为准。

★★★ 2026-10-11 定案：登录页**必须**带会话参数，否则就是「提示成功、实际没网」
------------------------------------------------------------------------
  同一个门户上并存两张不同的页面（抓下来对比过 title 和页面编号）：

    http://10.2.5.251/                     → 「注销页」  Dr.COMWebLoginID_1
    http://10.2.5.251/a79.htm?wlanuserip=… → 「上网登录页」Dr.COMWebLoginID_0

  门户确实有「会话绑定参数」这一套东西（a42.js 里有构造 otherParam 的代码），
  但 ★实测（2026-10-11 12:23 那次成功登录的日志）证明：
  pc 版 a79.htm 的登录表单 FORM#f3 里 **根本没有** 这四个隐藏域 ——

    登录表单 FORM#f3 的会话参数：
      原本 {'wlanuserip':'', 'wlanacname':'', 'mac':'', 'loginMethod':''}
      现在 {'wlanuserip':'10.52.128.21','wlanacname':'BRAS',
            'mac':'30-56-0F-7D-E1-21','loginMethod':'1'}
    · 表单里本来没有的域：['wlanuserip','wlanacname','mac','loginMethod']

  也就是说：**URL 上带不带 wlanuserip 参数都救不了它**（那次 URL 上是带全了的，
  表单域照样是空的）。真正的开关是 —— 点「登录」之前把这四个隐藏域显式补进表单。
  - 隐藏域齐全 → 认证请求带着端口绑定 → AC 把会话绑到本机 → 真能上网
  - 隐藏域为空 → AC 收到一条无绑定的登录请求 → 回「您已经成功登录。」
                但数据通路不放通 → 假成功（提示成功、实际没网）

  所以本文件里凡是要"打开登录页"的地方，一律走 real_login_url()：
    优先抄 AC 拦外网时自己给的参数（最忠实），抄不到就用本机 IP/网卡MAC + AC名 自己拼；
    点「登录」之前还会再读一遍表单隐藏域，**空的当场补上**（_ensure_session_fields）。

依赖：无。只用 Python 标准库 + 本机已装的 Edge / Chrome。
      （自己实现 WebSocket + CDP，不使用 Playwright / Selenium）

用法
------------------------------------------------------------------------
    python netlogin_ui.py                 # 图形界面
    python netlogin_ui.py --connect       # 直接连接（成功才返回 0）
    python netlogin_ui.py --relogin       # 注销 → 立刻重登（原子流程）
    python netlogin_ui.py --logout        # 走自服务把本机踢下线（按 IP 匹配）
    python netlogin_ui.py --check         # 只看状态（打开门户首页读状态）
    python netlogin_ui.py --offline       # 打开自服务界面
    python netlogin_ui.py --selftest      # 自检：启动浏览器并读出当前页面元素（只读）
    python netlogin_ui.py --headless      # 无界模式（不弹窗口）
    python netlogin_ui.py --setup         # 命令行配置

★ 收尾：**验证成功后会自动关掉「验证网站」那一页**（只关本程序自己打开的那一页，
  DevTools /json/close 按 target id；**不结束任何进程**，不动你浏览器里的其它标签页）；
  失败时什么都不关 —— 上面可能正开着真实登录页或自服务页，供你手动接管。
  想连浏览器一起关（激进档，会关掉你自己开的页面）：close_browser_on_success=true。
  想什么都不关（调试）：keep_browser=true。

打包成 EXE（可搬位置）
------------------------------------------------------------------------
    「校园网自动登录.exe」   双击即用，图形界面（无黑色控制台窗口）
    「netlogin_ui.exe」      命令行版，参数同上（双击会带一个控制台窗口）
                             给 .bat 调用 / 想看详细日志时用

    ★ 这两个 EXE 都是**单文件、免安装**，且**配置与日志就放在 EXE 旁边**：
      把 EXE 拷到任何文件夹（别的盘、U 盘、桌面都行），双击即可用，
      账号密码与日志跟着走，不依赖安装路径。
      若所在目录不可写（如 Program Files、只读 U 盘），
      会自动改用 %LOCALAPPDATA%\\CampusNetUI\\ 存配置与日志。
    ★ 运行前请确认：本机装了 Edge（或 Chrome）；且只留一个能上网的网卡。
"""

import time
import sys
_entry = time.time()
_created = None
if "--autostart" in sys.argv and sys.platform == "win32":
    try:
        import ctypes
        kernel = ctypes.windll.kernel32
        process = ctypes.c_void_p(-1)
        times = [ctypes.c_ulonglong() for _ in range(4)]
        if kernel.GetProcessTimes(process, *(ctypes.byref(t) for t in times)):
            _created = times[0].value / 10000000 - 11644473600
        sys._initial_priority = kernel.GetPriorityClass(process)
        if sys._initial_priority in (0x40, 0x4000):
            kernel.SetPriorityClass(process, 0x20)  # 仅本进程恢复普通优先级
    except Exception:
        pass

try:
    import base64
except ImportError:          # pragma: no cover
    # 本机这个模块就是标准库 base64 原样改名的一份（模块头注释即 RFC 3548 实现），
    # API（b64encode/b64decode）完全一致 → 打包成 EXE 时若没收进去，用标准库顶上。
    import base64 as base64
import ipaddress
import http.client
import json
import os
import queue
import random
import re
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
def xml_escape(value):
    from xml.sax.saxutils import escape
    return escape(value)

# ======================================================================
# 打包成「无控制台」EXE 时，sys.stdout / sys.stderr 可能是 None。
# 而本程序**所有**输出都经过 print()（包括 GUI 里往日志框推消息）——
# 一旦为 None，print 会抛 AttributeError，把整个界面一起带崩。
# 这里先补一个黑洞替代品，保证 windowed 形态下也能安全 print。
# ======================================================================
if sys.stdout is None:                      # pragma: no cover
    try:
        sys.stdout = open(os.devnull, "w", encoding="utf-8", errors="replace")
    except Exception:
        pass
if sys.stderr is None:                      # pragma: no cover
    try:
        sys.stderr = open(os.devnull, "w", encoding="utf-8", errors="replace")
    except Exception:
        pass


def _force_utf8_console():
    """把控制台切成 UTF-8，并保证 stdio **永远不抛编码异常**。

    ★ 2026-10-11（打包成 EXE 后才暴露的真 bug，必须留档）：
      中文 Windows 的控制台默认是 GBK(cp936)，而本程序输出里带 ✓ ★ ⚠ — 这些符号。
      直接 print 会抛 UnicodeEncodeError。后果**不是"少打印一行"那么简单**：

          def verify(self, ...):
              ...
              self.emit("  ✓ %s 打开成功，耗时 %.2f 秒…")   # ← 这一行先炸
              return True, sec, ...                        # ← 于是永远返回不到

      实测（D 盘搬移测试，13:16:09 那次）：`✓ https://weibo.com/ 打开成功，耗时 0.64 秒`
      这行打印失败 → verify() 抛异常 → **明明已经真的连上外网，却被报成"外网打不开"**。
      这正是「判错」一类最危险的缺陷：不是漏输出，而是把结论判反了。

      两道保险：
        ① 控制台代码页切成 65001（现代 Windows 终端能正确显示中文）；
        ② stdout/stderr 固定成 utf-8 + errors="replace"
           —— 这样**任何**字符都只会被替换成 ?，绝不会再抛异常。
    """
    try:
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        ctypes.windll.kernel32.SetConsoleCP(65001)
    except Exception:
        pass
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name, None)
        if stream is None:
            continue
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


_force_utf8_console()


# ======================================================================
# 路径：让程序「搬到哪都能用」（同时兼顾「脚本」与「单文件 EXE」两种形态）
# ----------------------------------------------------------------------
# ★ 2026-10-11（打包版新增）：本文件既能当脚本跑，也能被打成单文件 EXE。
#
#   打包后 `__file__` 指向 PyInstaller 每次启动才解压出来、退出即删的**临时目录**
#   （`sys._MEIPASS`）。所以配置/日志**绝对不能用 `__file__` 定位**——
#   否则：① 换个文件夹就找不到 config.json；② 日志写进临时目录、一退出就没了。
#
#   规则：
#     APP_DIR  = **程序自己所在的目录**（EXE 形态取 EXE 的目录，脚本形态取 .py 的目录）
#     DATA_DIR = APP_DIR；若 APP_DIR 不可写（例如放进 Program Files 或只读盘/U 盘写保护）
#                则退回 %LOCALAPPDATA%\CampusNetUI\
#   把整个文件夹拷到别的盘或 U 盘，双击即用，配置与日志跟着走。
# ======================================================================
def _app_dir():
    """程序所在目录。打包后取 EXE 的目录，未打包取本 .py 的目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _dir_writable(d):
    """真的写一个探针文件来判断可写 —— 只看权限位在很多 Windows 目录上会撒谎。"""
    try:
        os.makedirs(d, exist_ok=True)
        probe = os.path.join(d, ".wb_write_probe")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("1")
        os.remove(probe)
        return True
    except Exception:
        return False


def _unique_paths(paths):
    """去重且保持顺序（APP_DIR 与 DATA_DIR 相同时会出现同一个路径两次）。"""
    out = []
    for p in paths:
        if p and p not in out:
            out.append(p)
    return out


APP_DIR = _app_dir()
FALLBACK_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "CampusNetUI")
if _dir_writable(APP_DIR):
    DATA_DIR = APP_DIR
    DATA_DIR_FALLBACK = False
else:
    DATA_DIR = FALLBACK_DIR
    DATA_DIR_FALLBACK = True
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
    except Exception:
        pass

# 配置**保存**位置：程序（EXE）旁边，跟着程序走
CONFIG_FILE = os.path.join(DATA_DIR, "netlogin_ui.json")
# 配置**读取**顺序（靠前的优先，后面的只补前面缺的字段）：
#   1) 程序旁边的 netlogin_ui.json        ← 本程序保存配置就写这里
#   2) %LOCALAPPDATA%\CampusNetUI\netlogin_ui.json
#      ↑ 专治"换个位置就丢账号"：只要在这台机器上配过一次，
#        哪怕把 EXE 单独拖到别的盘，也能从用户目录把账号密码读回来。
#   3) 同目录下的旧 config.json（老版本只有账号密码那种）→ 迁移用
USER_CONFIG = os.path.join(FALLBACK_DIR, "netlogin_ui.json")
CONFIG_SEARCH = _unique_paths([CONFIG_FILE, USER_CONFIG])
LEGACY_CONFIGS = _unique_paths([os.path.join(APP_DIR, "config.json"),
                                os.path.join(DATA_DIR, "config.json")])
# 兼容旧代码里对单数名的引用
LEGACY_CONFIG = LEGACY_CONFIGS[0]
LOG_FILE = os.path.join(DATA_DIR, "netlogin_ui.log")
# 注销/重登这种「会把网先掐掉」的动作，跑之前先留个痕迹；
# 正常结束时清掉。如果它还在，说明上次跑到一半被中断了（窗口被关/进程被杀），
# 那么本机很可能正停在断网状态 —— 下次启动就能立刻看出来。
PENDING_FILE = os.path.join(DATA_DIR, ".relogin_pending")


def mark_pending(on, detail=""):
    try:
        if on:
            with open(PENDING_FILE, "w", encoding="utf-8") as f:
                f.write(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M:%S"),
                                    "detail": detail}, ensure_ascii=False))
        elif os.path.exists(PENDING_FILE):
            os.remove(PENDING_FILE)
    except Exception:
        pass


def pending_info():
    try:
        if os.path.exists(PENDING_FILE):
            with open(PENDING_FILE, "r", encoding="utf-8-sig") as f:
                return json.load(f)
    except Exception:
        pass


# ======================================================================
# 本机网络标识（零依赖）
# ----------------------------------------------------------------------
# ★ 2026-10-11 定案：门户的登录表单长这样（门户自己的 a42.js 里写的）——
#
#     otherParam += "<input type='hidden' name='wlanuserip' value='"+ getQueryString('wlanuserip') +"'>";
#     otherParam += "<input type='hidden' name='wlanacip'   value='"+ getQueryString('wlanacip')   +"'>";
#     otherParam += "<input type='hidden' name='wlanacname' value='"+ getQueryString('wlanacname') +"'>";
#     otherParam += "<input type='hidden' name='mac'        value='"+ getQueryString('mac')        +"'>";
#
#   也就是说：这几个「会话绑定参数」是从**页面 URL 的查询串**里取的。
#   - 打开 http://10.2.5.251/a79.htm?wlanuserip=…&wlanacname=…&mac=…  → 域里是真值 → 认证请求带着绑定 → 真能上网
#   - 打开 http://10.2.5.251/（光一个 IP，没有查询串）              → 域里全是空 → 认证请求没有绑定
#     → 门户回「您已经成功登录。」，但数据通路不放通 —— 就是「提示成功、实际没网」。
#
#   所以本文件里凡是要"打开登录页"的地方，都必须开上面那种**带参数的 a79.htm**。
#   下面这几个函数负责把参数凑齐（本机 IP / 网卡 MAC / AC 名）。
# ======================================================================

EDGE_PROBE = "http://edge-http.microsoft.com/captiveportal/generate_204"


class StopRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def valid_session(url, host):
    try:
        u = urllib.parse.urlsplit(url)
        if (u.scheme not in ("http", "https") or u.username is not None or
                u.hostname != host.lower() or u.path != "/a79.htm" or
                u.port not in (None, 80, 443) or "\\\\" in url or u.fragment):
            return False
        query = urllib.parse.parse_qs(u.query, keep_blank_values=True)
        if not (query.get("wlanacname", [""])[0] or query.get("wlanacip", [""])[0]):
            return False
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
            route.connect((host, 80))
            return query.get("wlanuserip") == [route.getsockname()[0]]
    except (ValueError, OSError):
        return False


def discover_session(probe, host, found, online=None):
    """只读取本次 HTTP 跳转，不向探测地址发送登录信息。"""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), StopRedirect())
        req = urllib.request.Request(probe, headers={"Cache-Control": "no-cache"})
        try:
            with opener.open(req, timeout=1.5) as resp:
                if online is not None and resp.status == 204 and probe == EDGE_PROBE:
                    online.set()
                    return
                import html
                body = html.unescape(resp.read(16384).decode("utf8", "ignore"))
                urls = re.findall(r"""https?://[^"'<>\s]+""", body)
        except urllib.error.HTTPError as exc:
            with exc:
                urls = [exc.headers.get("Location", "")] if 300 <= exc.code < 400 else []
        for url in urls:
            if valid_session(url, host):
                found.put(url)
                break
    except (OSError, ValueError, http.client.HTTPException):
        pass


def parse_portal_query(href, portal_host="10.2.5.251"):
    """从「AC 把我们弹过去的地址」里抠出真实登录页参数。

    形态（用户实机截图给的原文）：
        http://10.2.5.251/a79.htm?wlanuserip=10.52.128.21&wlanacname=BRAS
            &url=http://edge-http.microsoft.com/captiveportal/generate_204
            &mac=30-56-0F-7D-E1-21
    """
    if not href or "wlanuserip=" not in href:
        return {}
    if portal_host and urllib.parse.urlsplit(href).hostname != portal_host.lower():
        return {}
    q = {}
    for k in ("wlanuserip", "wlanacip", "wlanacname", "mac", "url",
              "session", "vlan", "loginMethod", "redirect", "ssid", "wlanusermac"):
        m = re.search(r"[?&]%s=([^&]*)" % re.escape(k), href)
        if m and m.group(1):
            q[k] = urllib.parse.unquote(m.group(1))
    return q if q.get("wlanuserip") else {}


def usable_ipv4(raw):
    """只接受可用于校园网会话匹配的 IPv4，排除空值、回环和未分配地址。"""
    try:
        ip = ipaddress.IPv4Address(str(raw or "").strip())
        return not (ip.is_loopback or ip.is_unspecified or ip.is_link_local or ip.is_multicast)
    except ipaddress.AddressValueError:
        return False


def local_ipv4(prefer_host="10.2.5.251"):
    """取路由选出的本机 IPv4；UDP connect 只选源地址，不发送数据包。"""
    for probe in (prefer_host, "10.2.5.251", "223.5.5.5", "8.8.8.8"):
        if not probe:
            continue
        s = None
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(1.5)
            s.connect((probe, 80))
            ip = s.getsockname()[0]
            if usable_ipv4(ip):
                return ip
        except Exception:
            pass
        finally:
            try:
                if s:
                    s.close()
            except Exception:
                pass
    return ""


def _netsh(args, timeout=8):
    """执行 Windows 网络查询/配置命令，返回 (退出码, 解码后的输出)。"""
    if os.name != "nt":
        raise RuntimeError("自动连接 Wi-Fi 仅支持 Windows")
    kw = {}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kw["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        proc = subprocess.run(["netsh"] + list(args), capture_output=True,
                              timeout=max(1, int(timeout)), **kw)
    except FileNotFoundError:
        raise RuntimeError("找不到 Windows 自带的 netsh 命令")
    except subprocess.TimeoutExpired:
        raise RuntimeError("netsh 执行超时：%s" % " ".join(args[:3]))
    raw = (proc.stdout or b"") + (b"\n" if proc.stdout and proc.stderr else b"") + (proc.stderr or b"")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("mbcs", "replace")
    return int(proc.returncode), text.strip()


def wifi_current_ssid():
    """返回当前无线连接 SSID；未连接时返回空串。"""
    rc, text = _netsh(["wlan", "show", "interfaces"])
    if rc != 0:
        raise RuntimeError("无法读取无线网卡状态：%s" % (text or "netsh 返回 %d" % rc))
    lowered = text.lower()
    if "no wireless interface" in lowered or "没有无线接口" in text or "未找到无线" in text:
        raise RuntimeError("这台电脑没有可用的无线网卡，或 WLAN 服务未启用")
    match = re.search(r"(?im)^\s*SSID\s*[:：]\s*(.*?)\s*$", text)
    return match.group(1).strip() if match else ""


def wifi_profile_exists(ssid, interface=None):
    args = ["wlan", "show", "profiles"]
    if interface:
        args.append("interface=" + interface)
    rc, text = _netsh(args)
    if rc != 0:
        raise RuntimeError("无法读取 Wi-Fi 配置：%s" % (text or "netsh 返回 %d" % rc))
    pattern = r"(?im)^\s*(?:all user profile|current user profile|所有用户配置文件|当前用户配置文件)\s*[:：]\s*(.*?)\s*$"
    return any(match.group(1).strip() == ssid for match in re.finditer(pattern, text))


def _wifi_ssid_now():
    """当前 SSID；读不到（开机早期 WLAN 服务还没起来）就当"没连上"，交给重试兜底。"""
    try:
        return wifi_current_ssid()
    except Exception:
        return ""


def flight_mode_enabled():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"System\CurrentControlSet\Control\RadioManagement\SystemRadioState") as key:
            return winreg.QueryValueEx(key, "")[0] == 1
    except OSError:
        return False


def boot_interface(target, guid=None):
    """按 GUID 跟踪主接口。从接口会随驱动重建，不能依赖接口顺序。"""
    rc, text = _netsh(["wlan", "show", "interfaces"], timeout=2)
    if rc:
        return None
    interfaces = []
    for block in re.split(r"(?im)(?=^[ \t]*(?:Name|名称)[ \t]*[:：])", text):
        fields = {k.strip().lower(): v.strip() for k, v in
                  re.findall(r"(?m)^[ \t]*([^:：\r\n]+)[:：](.*)$", block)}
        key = fields.get("guid", "").strip("{}").lower()
        name = fields.get("name") or fields.get("名称")
        role = fields.get("interface type") or fields.get("界面类型") or fields.get("接口类型", "")
        if not key or not name or (guid and key != guid):
            continue
        if ("primary interface" in fields or "主要界面" in fields or "主要接口" in fields
                or role.lower() in ("secondary", "辅助", "次要")):
            continue
        radio_off = bool(re.search(r"(?i)(?:software\s+off|软件\s*(?:已)?关闭|软件\s*关\b)", block))
        interfaces.append((key, name, fields.get("ssid", ""), radio_off))
    return next((item for item in interfaces if item[2] == target),
                interfaces[0] if len(interfaces) == 1 else None)


def wifi_event_choice(events, guid, target, current):
    """事件按新到旧排列。只有同接口成功手动连入其他网络才结束监测。"""
    for event in events:
        fields = {x.get("Name"): x.text or "" for x in event.findall(".//{*}Data")}
        if fields.get("InterfaceGuid", "").strip("{}").lower() != guid:
            continue
        event_id = event.findtext("./{*}System/{*}EventID")
        ssid = fields.get("SSID")
        mode = fields.get("ConnectionMode", "").lower()
        if event_id == "8001":
            if ssid == target:
                return "auto" if not current else "unknown"
            if ssid and ssid == current:
                if "手动" in mode or "manual" in mode:
                    return "manual"
                if "自动" in mode or "automat" in mode:
                    return "auto"
            return "unknown"
        if event_id == "8000" and current and ssid != target:
            return "unknown"
        if event_id == "8003":
            reason = fields.get("Reason", "").lower()
            if not current and ("驱动" in reason or "driver" in reason):
                return "driver"
            if "用户" in reason or "user" in reason:
                return "unknown"
            if not current:
                return "auto"
    return "unknown" if current else "auto"


def boot_wifi_choice(target, current, since_ms, guid):
    """读取本次开机以来的连接意图。缺少证据时保留其他网络。"""
    import xml.etree.ElementTree as ET
    query = ("*[System[(EventID=8000 or EventID=8001 or EventID=8003) "
             "and TimeCreated[timediff(@SystemTime) <= %d]]]" % int(since_ms))
    try:
        raw = subprocess.check_output(
            ["wevtutil", "qe", "Microsoft-Windows-WLAN-AutoConfig/Operational",
             "/q:" + query, "/rd:true", "/c:40", "/f:xml", "/e:Events", "/uni:true"],
            timeout=2, creationflags=subprocess.CREATE_NO_WINDOW, stderr=subprocess.DEVNULL)
        events = ET.fromstring(raw.decode("utf-16-le").lstrip("\ufeff"))
    except (OSError, subprocess.SubprocessError, ET.ParseError, UnicodeError):
        return "unknown"
    return wifi_event_choice(events, guid, target, current)


class SwitchReminder:
    """在监测主线程处理窗口消息，让联网和忽略操作都能结束倒计时。"""
    def __init__(self, target, current, emit):
        self.emit = emit
        self.ignored = False
        self.root = None
        self.start = time.monotonic()
        self.end = self.start + 90
        try:
            import tkinter as tk
            root = self.root = tk.Tk()
            root.withdraw()
            root.title("校园网自动登录")
            root.attributes("-topmost", True)
            root.resizable(False, False)
            root.configure(bg="white", padx=22, pady=16)
            root.protocol("WM_DELETE_WINDOW", self.ignore)
            tk.Label(root, text="连接校园网需手动切换至" + target,
                     font=("Microsoft YaHei UI", 12, "bold"), bg="white",
                     fg="#204d76").pack(anchor="w")
            tk.Label(root, text="当前网络：" + current + "。切换后将自动检查联网状态。",
                     wraplength=370, bg="white", justify="left").pack(anchor="w", pady=10)
            self.timer = tk.Label(root, bg="white", fg="#526980")
            self.timer.pack(anchor="w")
            tk.Button(root, text="忽略", command=self.ignore, width=9).pack(side="right", pady=(14,0))
            tk.Button(root, text="打开 WiFi 设置", command=self.settings).pack(
                side="right", padx=8, pady=(14,0))
            self.timer.configure(text="剩余 90 秒")
            root.update_idletasks()
            root.geometry("+%d+%d" % (max(0,(root.winfo_screenwidth()-root.winfo_reqwidth())//2),
                                       max(0,(root.winfo_screenheight()-root.winfo_reqheight())//2)))
            root.deiconify()
            root.lift()
            root.update()
            if not root.winfo_viewable():
                raise RuntimeError("窗口未映射")
            emit("切换提示已显示，置顶等待 90 秒")
        except Exception as exc:
            emit("切换提示创建失败：%s" % exc)
            self.close("窗口初始化失败")
            threading.Thread(target=show_boot_warning,
                             args=("连接校园网需手动切换至" + target,), daemon=True).start()

    def settings(self):
        try:
            os.startfile("ms-settings:network-wifi")
        except OSError as exc:
            self.emit("打开 WiFi 设置失败：%s" % exc)

    def ignore(self):
        self.ignored = True

    def tick(self):
        if self.root:
            self.timer.configure(text="剩余 %d 秒" % max(0,int(self.end-time.monotonic()+0.999)))
            self.root.update()

    def close(self, reason):
        if self.root:
            self.root.destroy()
            self.root = None
            self.emit("切换提示关闭，%s，持续 %.1f 秒" % (reason, time.monotonic()-self.start))


def show_boot_warning(detail):
    import ctypes
    try:
        ctypes.windll.user32.MessageBoxTimeoutW(None, detail, "校园网自动登录", 0x40030, 0, 15000)
    except (AttributeError, OSError):
        pass


def ensure_wifi_profile(ssid, emit=print, interface=None):
    """优先复用系统配置；缺少时按开放热点创建配置。

    注意：WLANProfile 的子节点有**固定顺序**（name → SSIDConfig →
    connectionType → connectionMode → MSM），插错位置（比如把 version 放到
    SSIDConfig 之后）会让 netsh 报「配置文件格式错误 0x80001 / 根结构无效」。
    这里按 Windows 官方 schema 顺序写，并显式声明 utf-8 编码。
    """
    if wifi_profile_exists(ssid, interface):
        return
    safe_ssid = xml_escape(ssid)
    profile = ('<?xml version="1.0" encoding="utf-8"?>\n'
               '<WLANProfile xmlns="http://www.microsoft.com/networking/WLAN/profile/v1">\n'
               '  <name>%s</name>\n'
               '  <SSIDConfig>\n'
               '    <SSID>\n'
               '      <name>%s</name>\n'
               '    </SSID>\n'
               '  </SSIDConfig>\n'
               '  <connectionType>ESS</connectionType>\n'
               '  <connectionMode>auto</connectionMode>\n'
               '  <MSM>\n'
               '    <security>\n'
               '      <authEncryption>\n'
               '        <authentication>open</authentication>\n'
               '        <encryption>none</encryption>\n'
               '        <useOneX>false</useOneX>\n'
               '      </authEncryption>\n'
               '    </security>\n'
               '  </MSM>\n'
               '</WLANProfile>\n') % (safe_ssid, safe_ssid)
    path = ""
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".xml", prefix="campusnet_wifi_",
                                         delete=False, encoding="utf-8") as handle:
            handle.write(profile)
            path = handle.name
        emit("  系统中没有 %s 的 Wi-Fi 配置，正在添加开放网络配置…" % ssid)
        args = ["wlan", "add", "profile", "filename=" + path, "user=current"]
        if interface:
            args.append("interface=" + interface)
        rc, text = _netsh(args, timeout=12)
        if rc != 0:
            # ★ 2026-12-14（开机连不上的真凶）：开机头几十秒 netsh 读不到「组策略 /
            #   其它用户范围」里的配置 —— 于是这里判"不存在"，add 却回「已存在，无法
            #   覆盖」。那条报错**不是**致命错误：配置本来就在，直接往下 connect 即可。
            #   真失败时 connect 也会失败，由外层的有界重试兜底。
            emit("  ⚠ 添加 Wi-Fi 配置未成功（%s）—— 多半是配置已存在，继续尝试连接。"
                 % (text or "netsh 返回 %d" % rc))
    finally:
        if path:
            try:
                os.remove(path)
            except OSError:
                pass


def ensure_wifi_connected(cfg, emit=print):
    """连接指定 Wi-Fi 并等待有效 IPv4；失败时禁止继续门户登录。

    ★ 2026-12-14（开机自启连不上 Wi-Fi 的修复）：开机头几十秒 Wlansvc / 网卡
      还没就绪，netsh wlan connect 会直接失败。旧代码**一次失败就 raise**，
      于是开机那一趟必然放弃（日志里反复出现「连接 CUMT_Stu 失败」）。
      现在改成有界重试：每 wifi_retry_gap 秒（默认 3）重发一次连接请求，
      关联最多花 wifi_connect_timeout 秒（默认 30），拿到 IP 再给
      wifi_ip_timeout 秒（默认 20）—— 最坏 50 秒，整体收在开机 1 分钟内。
      「配置文件已存在」这类 netsh 报错也不再致命（见 ensure_wifi_profile）。
    """
    ssid = str(cfg.get("wifi_ssid") or "CUMT_Stu").strip()
    if not ssid or len(ssid.encode("utf-8")) > 32:
        raise RuntimeError("Wi-Fi 名称为空或超过 32 字节")
    current = _wifi_ssid_now()
    if current == ssid:
        emit("无线模式：已连接 %s，无需重复连接" % ssid)
    else:
        emit("无线模式：当前 Wi-Fi = %s，准备连接 %s" % (current or "未连接", ssid))
        gap = max(0.5, float(cfg.get("wifi_retry_gap", 3.0)))
        budget = max(3.0, float(cfg.get("wifi_connect_timeout", 30)))
        deadline = time.time() + budget
        attempt = 0
        last = "还没发出连接请求"
        while True:
            check_cancel("连接 Wi-Fi")
            attempt += 1
            quiet = (lambda *_a, **_k: None) if attempt > 1 else emit
            try:
                ensure_wifi_profile(ssid, quiet)
            except TaskCancelled:
                raise
            except Exception as e:
                last = "准备 Wi-Fi 配置失败：%s" % e
                emit("  第 %d 次准备配置没成（%s）" % (attempt, last))
            else:
                try:
                    rc, text = _netsh(["wlan", "connect", "name=" + ssid, "ssid=" + ssid],
                                      timeout=12)
                except RuntimeError as exc:
                    rc, text = 1, str(exc)
                if rc == 0:
                    last = ""
                    emit("  已请求连接 %s（第 %d 次），等它关联上…" % (ssid, attempt))
                else:
                    last = text or ("netsh 返回 %d" % rc)
                    emit("  第 %d 次连接请求没被接受：%s" % (attempt, last))
            round_end = time.time() + gap
            while time.time() < round_end:
                check_cancel("等待 Wi-Fi 连接")
                if _wifi_ssid_now() == ssid:
                    break
                sleep_cancelable(0.5)
            if _wifi_ssid_now() == ssid:
                emit("  已连接 Wi-Fi：%s（第 %d 次尝试）" % (ssid, attempt))
                break
            if time.time() >= deadline:
                try:
                    wifi_current_ssid()      # 网卡 / WLAN 服务本身有问题 → 报原始原因
                except Exception as e:
                    raise RuntimeError("连接 %s 失败：%s" % (ssid, e))
                raise RuntimeError("等待连接 %s 超时（%.0f 秒内试了 %d 次）：%s"
                                   % (ssid, budget, attempt, last or "一直没关联上"))
            emit("  还没连上（%s），%.1f 秒后再试…" % (last or "等关联超时", gap))
    deadline = time.time() + max(0.0, float(cfg.get("wifi_ip_timeout", 20)))
    while True:
        check_cancel("等待校园网 IP")
        ip = local_ipv4(str(cfg.get("portal_host") or "10.2.5.251"))
        if usable_ipv4(ip) and _wifi_ssid_now() == ssid:
            emit("  本机校园网 IPv4：%s" % ip)
            return ip
        if time.time() >= deadline:
            raise RuntimeError("已连接 %s，但未获取有效校园网 IPv4" % ssid)
        if not _wifi_ssid_now():
            emit("  等待 IP 时无线连接丢失，重新请求关联")
            try:
                _netsh(["wlan", "connect", "name=" + ssid, "ssid=" + ssid], timeout=4)
            except RuntimeError as exc:
                emit(str(exc))
            sleep_cancelable(2)
        sleep_cancelable(1.0)


def norm_mac(raw, sep="-"):
    """把任意写法的 MAC 归一成 AC 页面上的样式：30-56-0F-7D-E1-21。"""
    h = re.sub(r"[^0-9A-Fa-f]", "", raw or "")
    if len(h) != 12:
        return ""
    h = h.upper()
    return sep.join(h[i:i + 2] for i in range(0, 12, 2))


# 门户自己告诉过我们的 MAC（注销页的 olmac / AC 跳转 URL 的 mac=）——最权威，优先用
_PORTAL_MAC = ""


def remember_portal_mac(mac):
    global _PORTAL_MAC
    m = norm_mac(mac)
    if m:
        _PORTAL_MAC = m
    return _PORTAL_MAC


def local_mac(ipv4="", getmac_timeout=6):
    """取「持有校园网 IP 的那块网卡」的 MAC，返回 AC 风格（大写+横线）。

    优先级：
      ① 门户自己给的（注销页 olmac / AC 跳转 URL 里的 mac=）
      ② ipconfig /all 里与校园网 IP 同一段的那块网卡
      ③ uuid.getnode()（可能选错网卡，只当兜底）
    """
    if _PORTAL_MAC:
        return _PORTAL_MAC

    # ② ipconfig /all：MAC 的正则跟语言无关，按"空行分块"找含目标 IP 的那一块
    if ipv4:
        try:
            kw = {}
            if hasattr(subprocess, "CREATE_NO_WINDOW"):
                kw["creationflags"] = subprocess.CREATE_NO_WINDOW
            raw = subprocess.run(["ipconfig", "/all"], capture_output=True,
                                 timeout=getmac_timeout, **kw).stdout or b""
            txt = raw.decode("gbk", "replace")
            for block in re.split(r"\r?\n\s*\r?\n", txt):
                if ipv4 not in block:
                    continue
                m = re.search(r"([0-9A-Fa-f]{2}(?:-[0-9A-Fa-f]{2}){5})", block)
                if m:
                    got = norm_mac(m.group(1))
                    if got and got != "00-00-00-00-00-00":
                        return got
        except Exception:
            pass

    # ③ uuid.getnode()：多播位为 1 说明是随机生成的假值，不能用
    try:
        node = uuid.getnode()
        if node and not ((node >> 40) & 0x01):
            got = norm_mac("%012x" % node)
            if got and got != "00-00-00-00-00-00":
                return got
    except Exception:
        pass
    return ""

    return None

APP_TITLE = "校园网自动登录"
APP_VERSION = "V1"
DEFAULT_TEST_URL = "https://www.bilibili.com/"
APP_SUBTITLE = "中国矿业大学 · 校园网一键登录工具"
BROWSER_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]

# ----------------------------------------------------------------------
# 页面元素选择器（全部来自门户真实页面，见 校园网诊断/问题诊断与修复.md 第十节）
#   登录页 pc.js  : input[name=DDDDD] / input[name=upass] / select[name=ISP_select]
#                   <form name=f3 onsubmit="return ee(3)"> <input name=0MKKey value=登录>
#   注销页 pc_1.js: <input name=logout type=button onclick="javascript:wc()" value="注 销">
#   成功页 pc_3.js: [name=PageTips] 文本 = "您已经成功登录。"
# ----------------------------------------------------------------------
SEL_ACCOUNT = 'input[name=DDDDD][type=text]'
SEL_PASSWORD = 'input[name=upass][type=password]'
SEL_CARRIER = 'select[name=ISP_select]'
SEL_LOGIN_BTN = 'input[name="0MKKey"][type=submit]'
SEL_LOGOUT_BTN = 'input[name=logout]'

DEFAULT_CONFIG = {
    "account": "",
    "password_b64": "",
    "carrier": "@unicom",

    "portal_host": "10.2.5.251",
    "portal_home": "http://10.2.5.251/",
    # ★ 真实登录页 = AC 拦外网时把浏览器弹过去的那个地址：
    #     http://10.2.5.251/a79.htm?wlanuserip=…&wlanacname=…&url=…&mac=…
    #   这些查询参数会被门户自己的 JS 写进登录表单的隐藏域（a42.js 里 getQueryString(...)），
    #   少了它们，认证请求就缺会话绑定 → 门户回「您已经成功登录。」但数据通路不放通。
    #   所以「打开登录页」一律走这个带参数的地址，不走光秃秃的 IP 首页。
    "portal_login_path": "/a79.htm",
    "login_page_ac_name": "BRAS",   # AC 跳转页里 wlanacname 的取值（AC 就是这么写的）
    "login_page_ac_ip": "",         # wlanacip：AC 跳转页里通常不带，留空则不拼
    "discover_login_page": True,    # 允许"先开外网被拦"来抄 AC 自己给的参数（最忠实）
    "discover_timeout": 9,
    "self_service": "http://202.119.196.6:8080/Self",
    # 自服务登录用的账号密码：留空 = 直接用上面校园网那套（实测同一个学号同一个密码）
    "self_service_account": "",
    "self_service_password_b64": "",
    "test_url": DEFAULT_TEST_URL,
    # ★ 认证成功的唯一判据：这一组站点里**至少有一个**能在浏览器里真打开
    #   （每一个都要过「浏览器错误页」检测）。加第二个站是为了防单站缓存/个例造成假象。
    # ★ v4.4（用户要求「测试两次改成一次即可」）：外网复核只测**一个**站点。
    #   原来放两个是为了防"单站缓存/个例"造成假象，但每多测一站，断网时就多干等
    #   一个超时 —— 用户机器上实测这一站已经足够说明问题，收益远小于代价。
    "test_urls": [DEFAULT_TEST_URL],
    "probe_url": "http://connect.rom.miui.com/generate_204",

    "debug_port": 9333,
    "browser": "",
    "headless": False,
    "wireless": False,
    "wifi_ssid": "CUMT_Stu",
    "wifi_connect_timeout": 30,       # 关联阶段的**总**预算：期间每 wifi_retry_gap 秒重发一次连接请求
    "wifi_ip_timeout": 20,            # 关联上之后等有效校园网 IPv4 的预算
    # ★ 2026-12-14：开机早期 Wlansvc 没就绪时 netsh 会连续失败，所以按 3 秒节奏重试，
    #   不再"一次失败就放弃"。30 + 20 = 最坏 50 秒，整体收在开机 1 分钟内。
    "wifi_retry_gap": 3.0,
    "window_size": "1400,1000",
    # ★ 2026-10-11（用户要求）：**验证成功后自动把「验证网站」那一页关掉。**
    #   注意分寸 —— 用户随后澄清过「浏览器活动是我在用」，所以默认档**只关
    #   本程序自己打开的那一页**（DevTools /json/close 按 target id），
    #   **不结束任何进程**；浏览器里用户自己的标签页/窗口一概不碰。
    #     close_browser_on_success = True  → 激进档：连浏览器进程一起结束
    #                                        （只认 Edge/Chrome 镜像名；会关掉
    #                                         用户自己开的页面，仅建议无人值守时开）
    #                              = False → 温和档（默认）
    #   失败/未确认时**一律保留**窗口（上面可能正开着真实登录页或自服务页）。
    "close_browser_on_success": False,
    # 调试开关：不论成功失败都留着浏览器、什么都不关（优先级最高）
    "keep_browser": False,

    # ★ 2026-10-11 v4.1（用户要求）：开机自启动。
    #   开关本身不在这里 —— 它在**注册表**里（HKCU\...\Run，见第六·五节）。
    #   这里只放「开机跑到那一步时怎么跑」的参数：
    # ★ v4.5（用户要求「把冗余的过程删掉」）：10 → 3。
    #   这个值只是"动手前让 Wi-Fi 关联稳一稳"的保险。而走到这一步时，
    #   程序已经成功做完两次真实网络动作（TCP 连上门户、HTTP 请求被门户 302 拦下），
    #   链路早就证明是通的 —— 原来干等 10 秒纯属白等。
    "autostart_delay": 3,
    # ★ v4.5：如果探针已经拿到 AC 给的登录页地址（= 确凿知道"被拦截、且参数在手"），
    #   连上面那 3 秒也省掉，只留 1 秒让那次 302 收尾。
    "autostart_fast_delay": 1.0,
    "autostart_wait_portal": 45,      # 最多等这么久让校园网门户可达；超出就认为不在校园网，安静跳过
    "autostart_require_portal": True, # True = 门户不可达就不折腾（在家/外网时开机不会乱弹窗）
    "autostart_attempts": 1,          # 最多登录几次（v4.4：2 → 1，用户要求「一次即可」）
    "autostart_retry_gap": 25,        # 两次登录之间等几秒
    # ★ 2026-12-14（用户要求「全程完全隐藏」）：原 autostart_headless /
    #   autostart_show_on_fail 两个开关已删除 —— 开机自启**永远**无头，
    #   失败也绝不开可见窗口。

    # ★ v4.4（用户要求「检测网络的时间缩短至 15 秒」）：三个外网等待的**上限**
    #   统一收到 15 秒（原来 22 / 30 / 30）。这三个值只是"最慢多久放弃"，
    #   页面一就绪就会提前返回，所以正常情况根本没有影响；真正受影响的是
    #   断网/被拦截时 —— 原来每一步都要干等满，一次登录能被拖到两分钟以上
    #   （实测开机自启动跑了近 3 分钟，用户以为它根本没跑）。
    "wait_login_page": 15,
    "wait_portal_result": 15,
    "nav_timeout": 15,
    # ★ v4.5：动手填表前，最多等这么久让登录表单真的渲染出来（输入框 + 登录按钮都在）。
    #   一就绪立刻返回，正常 <0.5 秒；它替代的是原来那句写死的 sleep 1.2 秒 ——
    #   既更快，又堵住了「窗体还没渲染齐就开始输入 → 键入被丢掉」那个偶发失败。
    "form_ready_wait": 6,
    "type_delay_ms": 55,
    # ★ v4.4：登录尝试 2 次改 1 次（用户要求「测试两次改成一次」）。
    #   失败后界面停在失败态，再点一次「登录」即可 —— 单次现在十几秒，比自动重试更好等。
    "max_attempts": 1,
    # 注销后 AC 有「宽限期」（会话已清、数据通路还通一小会儿）。
    # 登录完必须等过这段时间再测外网，否则会把失败误判成成功。
    "recheck_delay": 3.0,
    # 点完注销后，最多等这么久让门户真的变回登录页（实测注销不是瞬时的，
    # 固定 sleep 2 秒会误判成「注销失败」）
    "logout_wait": 15,
}

# 运营商下拉框在真实登录页里的可选值（pc.js 的 ISP_select）
CARRIER_CHOICES = [
    ("中国联通", "@unicom"),
    ("中国移动", "@cmcc"),
    ("中国电信", "@telecom"),
    ("校园网(仅校内)", ""),
]

_LOG_LOCK = threading.Lock()


# ======================================================================
#  可中止执行（v4.4，用户要求：程序跑起来以后要能「停止」）
# ======================================================================
class LoginFormUnavailable(Exception):
    """尚未提交凭据，可以重新探测登录页。"""


class AuthenticationTimeout(Exception):
    """门户明确返回认证超时。"""


class TaskCancelled(Exception):
    """用户按了「停止」。

    ★ 为什么用异常而不是杀线程：Python 没有安全的线程强杀，硬杀在 CDP 通信
      中途会把调试端口/浏览器留在半死状态（下次"复用已打开的浏览器"必炸）。
      在"检查点"抛异常，让每一层用它自己的 finally 正常收尾，是唯一可靠的做法。
    """


_CANCEL = threading.Event()


def cancel_requested():
    return _CANCEL.is_set()


def request_cancel():
    """界面上的「停止」按下去时调它 —— 只是插一面旗，不动线程。"""
    _CANCEL.set()


def clear_cancel():
    """开始一个新任务前必须清旗，否则上一轮的停止会立刻把这一轮也掐掉。"""
    _CANCEL.clear()


def check_cancel(where=""):
    """耗时操作的检查点：已经请求停止就抛 TaskCancelled。"""
    if _CANCEL.is_set():
        raise TaskCancelled("已停止" + ("（%s）" % where if where else ""))


def sleep_cancelable(seconds, step=0.2):
    """可被打断的 sleep：分片睡，每片之间看一眼有没有人按「停止」。

    开机自启动那种"等 10 秒让网络稳定"的等待，用普通 sleep 的话用户点了停止
    也得干等完那 10 秒 —— 这里可以立刻响应。
    """
    end = time.time() + max(0.0, float(seconds))
    while True:
        check_cancel("等待中")
        left = end - time.time()
        if left <= 0:
            return
        time.sleep(min(step, left))


def log(line):
    now = time.time()
    stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)) + ".%03d" % int(now*1000%1000)
    line = re.sub(r"(https?://[^\s?]+)\?\S+", r"\1?[已隐藏]", str(line))
    if "学号输入框" in line or "会话参数：" in line or "会话参数:" in line:
        line = line.split("：")[0].split(":")[0] + " [已隐藏]"
    line = re.sub(r"(?i)\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b|\b[0-9a-f]{12}\b|\b(?:\d{1,3}\.){3}\d{1,3}\b", "***", line)
    text = "[%s] %s" % (stamp, line)
    with _LOG_LOCK:
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except Exception:
            pass
    return text


# ======================================================================
#  一、极简 WebSocket 客户端（RFC6455，只用标准库）
# ======================================================================
class WSClient(object):
    def __init__(self, url, connect_timeout=15):
        m = re.match(r"^ws://([^/:]+):(\d+)(/.*)$", url)
        if not m:
            raise ValueError("无法解析 WebSocket 地址: %s" % url)
        host, port, path = m.group(1), int(m.group(2)), m.group(3)
        self.sock = socket.create_connection((host, port), timeout=connect_timeout)
        self.sock.settimeout(connect_timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = ("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\n"
               "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
               "Sec-WebSocket-Version: 13\r\n\r\n") % (path, host, port, key)
        self.sock.sendall(req.encode("ascii"))

        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("WebSocket 握手失败：连接被关闭")
            buf += chunk
        head, _, rest = buf.partition(b"\r\n\r\n")
        status = head.split(b"\r\n")[0]
        if b" 101" not in status:
            raise RuntimeError("WebSocket 握手失败：%s" % status.decode("latin1")[:120])
        self._buf = rest
        self.sock.settimeout(0.4)

    def _recv_exact(self, n, deadline):
        while len(self._buf) < n:
            remain = deadline - time.time()
            if remain <= 0:
                raise TimeoutError("WebSocket 读超时")
            self.sock.settimeout(min(remain, 1.0))
            try:
                chunk = self.sock.recv(65536)
            except socket.timeout:
                continue
            if not chunk:
                raise ConnectionError("WebSocket 连接已关闭")
            self._buf += chunk
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def _read_frame(self, deadline):
        h = self._recv_exact(2, deadline)
        b1, b2 = h[0], h[1]
        fin, opcode = b1 & 0x80, b1 & 0x0F
        masked, length = b2 & 0x80, b2 & 0x7F
        if length == 126:
            length = struct.unpack("!H", self._recv_exact(2, deadline))[0]
        elif length == 127:
            length = struct.unpack("!Q", self._recv_exact(8, deadline))[0]
        mask = self._recv_exact(4, deadline) if masked else None
        data = self._recv_exact(length, deadline) if length else b""
        if mask:
            data = bytes(ch ^ mask[i % 4] for i, ch in enumerate(data))
        return fin, opcode, data

    def send_text(self, text):
        payload = text.encode("utf-8")
        n = len(payload)
        if n < 126:
            header = struct.pack("!BB", 0x81, 0x80 | n)
        elif n < 65536:
            header = struct.pack("!BBH", 0x81, 0x80 | 126, n)
        else:
            header = struct.pack("!BBQ", 0x81, 0x80 | 127, n)
        mask = os.urandom(4)
        body = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(header + mask + body)

    def _send_control(self, opcode, data=b""):
        mask = os.urandom(4)
        body = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(struct.pack("!BB", 0x80 | opcode, 0x80 | len(data)) + mask + body)

    def recv_message(self, timeout=1.0):
        """返回一条完整文本消息；超时返回 None。"""
        deadline = time.time() + timeout
        chunks = []
        while True:
            fin, opcode, data = self._read_frame(deadline)
            if opcode == 0x9:            # ping
                self._send_control(0xA, data)
                continue
            if opcode == 0xA:            # pong
                continue
            if opcode == 0x8:            # close
                raise ConnectionError("WebSocket 被对端关闭")
            chunks.append(data)
            if fin:
                return b"".join(chunks).decode("utf-8", "replace")

    def close(self):
        try:
            self._send_control(0x8)
        except Exception:
            pass
        try:
            self.sock.close()
        except Exception:
            pass


# ======================================================================
#  二、CDP 客户端（Chrome DevTools Protocol）
# ======================================================================
class CDPError(RuntimeError):
    pass


class CDP(object):
    def __init__(self, ws):
        self.ws = ws
        self._id = 0
        self._lock = threading.Lock()
        self._pending = {}
        self._events = []
        self._stop = False
        self.dead = False
        self._dialog_lock = threading.Lock()
        self._dialog_busy = False
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    # ---------- 内部 ----------
    def _read_loop(self):
        while not self._stop:
            try:
                raw = self.ws.recv_message(1.0)
            except TimeoutError:
                continue
            except Exception:
                self.dead = True
                return
            if not raw:
                continue
            try:
                msg = json.loads(raw)
            except Exception:
                continue
            mid = msg.get("id")
            if mid is not None:
                with self._lock:
                    slot = self._pending.pop(mid, None)
                if slot is not None:
                    slot["resp"] = msg
                    slot["ev"].set()
                continue
            self._events.append(msg)
            if len(self._events) > 5000:
                del self._events[:2500]
            if msg.get("method") == "Page.javascriptDialogOpening":
                # 原生对话框会阻塞页面，必须自动确认，否则后续全卡住
                threading.Thread(target=self._auto_accept_dialog, daemon=True).start()

    def _auto_accept_dialog(self):
        with self._dialog_lock:
            if self._dialog_busy:
                return
            self._dialog_busy = True
        try:
            time.sleep(0.25)
            self.call("Page.handleJavaScriptDialog", {"accept": True}, timeout=6)
        except Exception:
            pass
        finally:
            with self._dialog_lock:
                self._dialog_busy = False

    # ---------- 对外 ----------
    def call(self, method, params=None, timeout=30):
        with self._lock:
            self._id += 1
            mid = self._id
            slot = {"ev": threading.Event(), "resp": None}
            self._pending[mid] = slot
        self.ws.send_text(json.dumps({"id": mid, "method": method, "params": params or {}}))
        if not slot["ev"].wait(timeout):
            with self._lock:
                self._pending.pop(mid, None)
            raise TimeoutError("CDP 调用超时: %s" % method)
        resp = slot["resp"] or {}
        if "error" in resp:
            raise CDPError("%s -> %s" % (method, resp["error"].get("message")))
        return resp.get("result", {})

    def wait_event(self, method, timeout=10):
        end = time.time() + timeout
        while True:
            for ev in list(self._events):
                if ev.get("method") == method:
                    self._events.remove(ev)
                    return ev.get("params", {})
            if time.time() >= end:
                return None
            time.sleep(0.04)

    def clear_events(self):
        self._events = []

    def close(self):
        self._stop = True
        try:
            self.ws.close()
        except Exception:
            pass


# ======================================================================
#  三、页面操作（真实鼠标 / 真实键盘）
# ======================================================================
JS_HELPERS = r"""
function __vis(e){
  if(!e) return false;
  var r = e.getBoundingClientRect();
  return r.width > 1 && r.height > 1;
}
function __all(sel){
  var out = [];
  function grab(root){
    try{
      return Array.prototype.slice.call(root.querySelectorAll(sel));
    }catch(e){
      // ★ 门户的登录按钮叫 name="0MKKey"，以数字开头 —— 不写引号时 CSS 选择器非法，
      //   querySelectorAll 会直接抛 SyntaxError。这里自动给属性值补上引号再试一次。
      var fixed = sel.replace(/\[([A-Za-z_-][\w-]*)=([^"'\]\[]+)\]/g, '[$1="$2"]');
      try{ return Array.prototype.slice.call(root.querySelectorAll(fixed)); }catch(e2){ return []; }
    }
  }
  out = out.concat(grab(document));
  var fr = document.querySelectorAll('iframe');
  for(var i=0;i<fr.length;i++){
    try{
      var d = fr[i].contentDocument;
      if(d) out = out.concat(grab(d));
    }catch(err){}
  }
  return out;
}
function __q(sel){
  var list = __all(sel), first = null;
  for(var i=0;i<list.length;i++){
    if(!first) first = list[i];
    if(__vis(list[i])) return list[i];
  }
  return first;
}
function __abs(el){
  var r = el.getBoundingClientRect();
  var x = r.left, y = r.top;
  var win = el.ownerDocument.defaultView, fr = win.frameElement, guard = 0;
  while(fr && guard++ < 5){
    var fr2 = fr.getBoundingClientRect();
    x += fr2.left; y += fr2.top;
    win = fr.ownerDocument.defaultView; fr = win.frameElement;
  }
  return {x:x, y:y, w:r.width, h:r.height};
}
function __desc(el){
  return {tag: el.tagName,
          name: el.getAttribute('name') || '',
          id: el.id || '',
          type: el.getAttribute('type') || '',
          value: el.value === undefined ? '' : String(el.value).slice(0, 40)};
}
"""

JS_SCROLL = r"""
var e = __q(%s);
if(!e) return null;
try{ e.scrollIntoView({block:'center', inline:'center'}); }catch(err){}
return true;
"""

JS_RECT = r"""
var e = __q(%s);
if(!e) return null;
var r = e.getBoundingClientRect();
var a = __abs(e);
var d = __desc(e);
d.x = a.x; d.y = a.y; d.w = r.width; d.h = r.height;
d.visible = __vis(e);
return d;
"""

JS_INFO = r"""
var acc = __q('input[name=DDDDD][type=text]');
var pwd = __q('input[name=upass][type=password]');
var sub = __q('input[name="0MKKey"][type=submit]');
var sel = __q('select[name=ISP_select]');
var out = __q('input[name=logout]');
var tips = '';
var t = __q('[name=PageTips]');
if(t) tips = (t.innerText || t.value || '');
var body = '';
try{ body = document.body ? document.body.innerText : ''; }catch(e){}
var html = '';
try{ html = document.documentElement ? document.documentElement.outerHTML.slice(0, 6000) : ''; }catch(e){}
// ★ 浏览器网络错误页检测（"连接到网络" / ERR_xxx）：
//   错误页的 readyState 同样是 complete，只看加载完成会把「打不开」误判成「打开成功」。
var errPage = false;
try{
  errPage = !!document.querySelector(
      '#main-frame-error, .neterror, #error-information-button, .error-code, #reload-button');
  if(!errPage && body){
    errPage = /ERR_(CONNECTION|NETWORK|INTERNET|NAME|TIMED|PROXY|ADDRESS|EMPTY|SSL|CERT|TOO_MANY|BLOCKED|UNSAFE|RESET)[A-Z_]*/.test(body);
  }
}catch(e){}
return {
  href: location.href,
  title: document.title,
  ready: document.readyState,
  errPage: errPage,
  hasAccount: __vis(acc),
  hasPassword: __vis(pwd),
  hasSubmit: __vis(sub),
  hasCarrier: __vis(sel),
  hasLogout: __vis(out),
  carrierOptions: sel ? Array.prototype.map.call(sel.options, function(o){return o.value;}) : [],
  tips: (tips || '').replace(/\s+/g, ' ').slice(0, 120),
  body: (body || '').replace(/\s+/g, ' ').slice(0, 400),
  html: html
};
"""

JS_SET_CARRIER = r"""
var s = __q(%s);
if(!s) return {ok:false, msg:'页面上没有运营商下拉框'};
var want = %s;
var hit = null;
var opts = [];
for(var i=0;i<s.options.length;i++){
  opts.push(s.options[i].value + '=' + s.options[i].text);
  if(s.options[i].value === want){ hit = s.options[i]; }
}
if(!hit) return {ok:false, msg:'下拉框里没有这个值', options:opts};
hit.selected = true;
s.value = want;
try{ s.dispatchEvent(new Event('input', {bubbles:true})); }catch(e){}
try{ s.dispatchEvent(new Event('change', {bubbles:true})); }catch(e){}
return {ok:true, value:s.value, text:hit.text, options:opts};
"""

# ★ 点击前的「命中校验」：算出坐标后，先用 elementFromPoint 问一句
#   "这个点上现在站着的是谁？" —— 是本元素（或其内部节点）才算数。
#   为什么要这一步：门户注销页上，「注 销」按钮上方 66px 就是「登录自服务注销」链接，
#   一旦坐标算偏、页面重排、或有东西盖在上面，点下去就会跑到别的链接上（实测过这个坑）。
JS_HITTEST = r"""
var e = __q(%s);
if(!e) return {ok:false, err:'not found'};
var r = e.getBoundingClientRect();
function own(el){ return !!(el && (el === e || (e.contains && e.contains(el)))); }
var cx = Math.round(r.left + r.width/2), cy = Math.round(r.top + r.height/2);
function describe(t){
  if(!t) return '(null)';
  var nm = (t.getAttribute && t.getAttribute('name')) ? ('[name=' + t.getAttribute('name') + ']') : '';
  var tx = String(t.value || t.innerText || t.textContent || '').replace(/\s+/g,' ').trim().slice(0,20);
  return t.tagName + nm + ' ' + tx;
}
var t = document.elementFromPoint(cx, cy);
if(own(t)) return {ok:true, x:cx, y:cy, hit:describe(t)};
// 中心点被挡 → 在矩形内 3x3 采样，找一个真能命中的位置
var best = null;
for(var iy=0; iy<3 && !best; iy++){
  for(var ix=0; ix<3 && !best; ix++){
    var px = Math.round(r.left + r.width*(ix+0.5)/3);
    var py = Math.round(r.top + r.height*(iy+0.5)/3);
    if(px <= 0 || py <= 0) continue;
    if(own(document.elementFromPoint(px, py))) best = {x:px, y:py};
  }
}
return {ok:false, x:cx, y:cy, best:best, obstacle:describe(t)};
"""

JS_FIND_CONFIRM = r"""
var keys = ['确定','确 定','确认','确认注销','是','OK','Yes'];
var nodes = document.querySelectorAll('a,button,input,span,div,td');
var first = null;
function own(el, e){ return !!(el && (el === e || (e.contains && e.contains(el)))); }
for(var i=0;i<nodes.length;i++){
  var e = nodes[i];
  var txt = '';
  if(e.tagName === 'INPUT'){ txt = e.value || ''; }
  else { txt = e.innerText || e.textContent || ''; }
  txt = txt.replace(/\s+/g, '');
  if(!txt || txt.length > 8) continue;
  var matched = false;
  for(var k=0;k<keys.length;k++){ if(txt === keys[k].replace(/\s+/g,'')){ matched = true; break; } }
  if(!matched) continue;
  if(!__vis(e)) continue;
  var a = __abs(e), r = e.getBoundingClientRect();
  var cx = a.x + r.width/2, cy = a.y + r.height/2;
  if(cx <= 0 || cy <= 0) continue;
  var rec = {x: cx, y: cy, text: txt, tag: e.tagName,
             cls: String(e.className || '').slice(0, 40)};
  // ★ 命中校验：这个坐标上站着的是它自己吗？（弹层可能被别的东西盖住）
  var t = document.elementFromPoint(Math.round(cx), Math.round(cy));
  rec.hit = t ? (t.tagName + (t.getAttribute('name') ? ('[name='+t.getAttribute('name')+']') : '')) : '(null)';
  rec.ok = own(t, e);
  if(rec.ok) return rec;
  if(!first) first = rec;
}
return first;   // 都点不到时，返回第一个候选（带 ok:false），由调用方决定
"""

# ★ 2026-10-11 新增：走**自服务**强制下线，替代门户那个点不动的「注 销」按钮。
#   实测：门户 `input[name=logout]` 点了、确认框也点了（boxy-btn1），
#   但紧接着探外网仍「没被拦」——注销根本没生效。而自服务的「在线信息」表里
#   每条记录后面都有一个「注销」，是**管理侧**操作，才是真能断开的那个。
SELF_SEL_ACCOUNT = "input#account"
SELF_SEL_PASSWORD = "input#password"
SELF_SEL_SUBMIT = 'button[name="submit"]'

JS_SELF_STATE = r"""
var t = document.body ? (document.body.innerText || '') : '';
var out = {
  href: location.href, title: document.title,
  hasLoginForm: !!document.querySelector('input#account'),
  needCaptcha: false, captchaTries: '',
  loggedIn: false
};
var rd = document.querySelector('#randomDiv');
if(rd){
  var cs = (window.getComputedStyle ? getComputedStyle(rd) : null);
  out.captchaTries = String(rd.getAttribute('data-trytimes') || '');
  if(cs && cs.display && cs.display !== 'none') out.needCaptcha = true;
  if(rd.className && rd.className.indexOf('hide') < 0) out.needCaptcha = true;
}
var ce = document.querySelector('input#code');
if(ce){
  var r = ce.getBoundingClientRect();
  if(r.width > 1 && r.height > 1) out.needCaptcha = true;
}
out.loggedIn = (t.indexOf('在线信息') >= 0) || (location.href.indexOf('/dashboard') >= 0);
return out;
"""

# 在「在线信息」表里找 IP == 本机 的行，把该行的「注销」标上 data-wb-logout="1"，
# 之后用 page.click('[data-wb-logout="1"]') 去真实点击（这样能蹭上命中校验）。
JS_SELF_MARK_LOGOUT = r"""
var myip = %s;
var out = {rows: 0, marked: 0, info: [], allIps: []};
var tbs = document.querySelectorAll('table');
for(var i=0;i<tbs.length;i++){
  var tb = tbs[i];
  var headTxt = '';
  if(tb.rows && tb.rows.length){
    for(var h=0;h<tb.rows[0].cells.length;h++){
      headTxt += String(tb.rows[0].cells[h].innerText || '');
    }
  }
  // 只认「在线信息」那张表：表头同时含「上线时间」和「操作」
  if(headTxt.indexOf('上线时间') < 0 || headTxt.indexOf('操作') < 0) continue;
  for(var r=1;r<tb.rows.length;r++){
    var row = tb.rows[r];
    var cells = [];
    for(var c=0;c<row.cells.length;c++){
      cells.push(String(row.cells[c].innerText || '').replace(/\s+/g,' ').trim());
    }
    var rowIp = (cells.length > 1) ? cells[1] : '';
    out.allIps.push(rowIp);
    if(rowIp !== myip) continue;      // ★ 按 IP 精确匹配「本机」
    out.rows++;
    var els = row.querySelectorAll('a,button,input');
    for(var k=0;k<els.length;k++){
      var e = els[k];
      var tx = String(e.value || e.innerText || e.textContent || '').replace(/\s+/g,'').trim();
      if(tx !== '注销' && tx !== '强制下线' && tx !== '下线') continue;
      e.setAttribute('data-wb-logout', '1');
      out.marked++;
      out.info.push(cells.join(' | '));
      break;
    }
  }
}
out.found = (out.marked > 0);
return out;
"""

JS_PROBE = r"""
var html = '';
try{ html = document.documentElement ? document.documentElement.outerHTML.slice(0, 6000) : ''; } catch(e){}
var host = %s;
return {
  href: location.href,
  title: document.title,
  hijacked: (location.href.indexOf(host) >= 0) ||
            /Dr\.COMWebLoginID/i.test(html) ||
            !!__q('input[name=DDDDD]'),
  hasLoginBox: !!__q('input[name=DDDDD]')
};
"""


# 读出登录表单里那几个「会话绑定隐藏域」，凡是空的就用本机信息补上。
# ★ 这是「提示成功、实际没网」的根治措施：这些域是从页面 URL 查询串取的
#   （见本文件顶部注释里引的 a42.js 原文），URL 上没带就没值，登录请求缺绑定。
JS_FIX_LOGIN_HIDDEN = r"""
var want = %s;
var out = {ok:false, msg:'', forms:[], before:{}, after:{}, filled:[], absent:[]};
var acc = null;
try{ acc = __q('input[name=DDDDD][type=text]'); }catch(e){}
if(!acc){
  out.msg = '页面上没有账号输入框（当前不是门户登录页），跳过会话参数自检';
  return out;
}
// ★ 登录表单 = 账号输入框所属的那个 form。
//   门户的登录入口是 ee(form_id) → window.f3（name='f3'），提交的就是它。
//   不能乱拿 document.forms[0] —— 门户页上还有个 PostForm，注到那儿等于白注。
var forms = [];
try{
  if(acc.form){ forms.push(acc.form); }
  else{
    var n = acc;
    while(n && n.tagName !== 'FORM'){ n = n.parentNode; }
    if(n) forms.push(n);
  }
}catch(e){}
if(!forms.length){
  out.msg = '找不到账号输入框所属的表单，跳过';
  return out;
}
out.ok = true;
out.forms = [];
for(var i=0;i<forms.length;i++){
  var f = forms[i];
  out.forms.push((f.tagName || '') + (f.name ? ('#' + f.name) : '') + (f.id ? ('@' + f.id) : ''));
}
function __fin(root, name){
  var list = root.querySelectorAll ? root.querySelectorAll("input[name='" + name + "']") : [];
  return list && list.length ? list[0] : null;
}
for(var k in want){
  var v = want[k];
  var el = null;
  for(var i=0;i<forms.length;i++){ el = __fin(forms[i], k); if(el) break; }
  out.before[k] = el ? (el.value || '') : '';
  if(el){
    if(!el.value && v){ el.value = v; out.filled.push(k); }
  } else {
    out.absent.push(k);
    if(v){
      el = document.createElement('input');
      el.setAttribute('type', 'hidden');
      el.setAttribute('name', k);
      el.value = v;
      forms[0].appendChild(el);
      out.filled.push(k + '(新建)');
    }
  }
  out.after[k] = el ? (el.value || '') : (v || '');
}
return out;
"""


class Page(object):
    def __init__(self, cdp, emit=print):
        self.cdp = cdp
        self.emit = emit

    # ---------- 基础 ----------
    def js(self, body, timeout=25):
        expr = "(function(){\n%s\n%s\n})()" % (JS_HELPERS, body)
        res = self.cdp.call("Runtime.evaluate",
                            {"expression": expr, "returnByValue": True, "awaitPromise": True},
                            timeout=timeout)
        if res.get("exceptionDetails"):
            desc = res["exceptionDetails"].get("exception", {}).get("description") or \
                   res["exceptionDetails"].get("text", "JS 异常")
            raise RuntimeError("页面脚本异常: %s" % str(desc)[:200])
        return res.get("result", {}).get("value")

    def info(self, timeout=15):
        try:
            return self.js(JS_INFO, timeout=timeout) or {}
        except Exception:
            return {}

    def rect(self, selector):
        q = json.dumps(selector)
        try:
            self.js(JS_SCROLL % q, timeout=10)
        except Exception:
            pass
        sleep_cancelable(0.12)
        try:
            return self.js(JS_RECT % q, timeout=10)
        except Exception:
            return None

    # ---------- 真实鼠标 ----------
    def _mouse(self, x, y):
        self.cdp.call("Input.dispatchMouseEvent",
                      {"type": "mouseMoved", "x": x, "y": y, "button": "none", "clickCount": 0})
        sleep_cancelable(random.uniform(0.04, 0.09))
        self.cdp.call("Input.dispatchMouseEvent",
                      {"type": "mousePressed", "x": x, "y": y, "button": "left",
                       "buttons": 1, "clickCount": 1})
        sleep_cancelable(random.uniform(0.05, 0.13))
        self.cdp.call("Input.dispatchMouseEvent",
                      {"type": "mouseReleased", "x": x, "y": y, "button": "left",
                       "buttons": 0, "clickCount": 1})

    def click_at(self, x, y):
        self._mouse(x, y)

    def click(self, selector, label=None):
        label = label or selector
        r = self.rect(selector)
        if not r:
            raise RuntimeError("页面上找不到元素：%s" % label)
        if not r.get("visible"):
            raise RuntimeError("元素存在但不可见（可能页面还没渲染完）：%s" % label)
        x, y = r["x"] + r["w"] / 2.0, r["y"] + r["h"] / 2.0
        # ★ 命中校验：确认这个坐标上站着的确实是目标（防止点到盖在上面的东西
        #   或旁边的邻居 —— 门户注销页上就有「登录自服务注销」紧挨着「注 销」）
        try:
            hit = self.js(JS_HITTEST % json.dumps(selector), timeout=10)
        except Exception:
            hit = None
        if isinstance(hit, dict):
            if hit.get("ok"):
                x, y = hit.get("x", x), hit.get("y", y)
            elif hit.get("best"):
                b = hit["best"]
                self.emit("    · 「%s」中心点被 %s 占着，改点它矩形内的可用位置"
                          % (label, hit.get("obstacle")))
                x, y = b.get("x", x), b.get("y", y)
            elif not hit.get("err"):
                self.emit("    ⚠ 「%s」整块都点不到（中心被 %s 占着），仍按中心点尝试"
                          % (label, hit.get("obstacle")))
        self.emit("    · 鼠标点击「%s」 @ (%d, %d)" % (label, x, y))
        self._mouse(x, y)
        return r

    # ---------- 真实键盘 ----------
    def _key_down_up(self, ch):
        self.cdp.call("Input.dispatchKeyEvent",
                      {"type": "keyDown", "key": ch, "text": ch, "unmodifiedText": ch})
        self.cdp.call("Input.dispatchKeyEvent", {"type": "keyUp", "key": ch})

    def _select_all_delete(self):
        for typ in ("keyDown", "keyUp"):
            self.cdp.call("Input.dispatchKeyEvent",
                          {"type": typ, "key": "a", "code": "KeyA", "modifiers": 2,
                           "windowsVirtualKeyCode": 65, "nativeVirtualKeyCode": 65})
        for typ in ("keyDown", "keyUp"):
            self.cdp.call("Input.dispatchKeyEvent",
                          {"type": typ, "key": "Delete", "code": "Delete",
                           "windowsVirtualKeyCode": 46, "nativeVirtualKeyCode": 46})

    def _hard_clear(self, selector):
        """把输入框清空 —— 先走真实键盘，再**回读确认**；不干净就用 JS 兜底清空。

        ★ 2026-10-12 实证（日志 10:57:5x）：`_select_all_delete()` 发出的
          Ctrl+A / Delete 在**页面还没完全就绪**时会被丢掉，输入框里留着残留。
          旧代码发完就当清干净了，于是"回读不符 → 重试"的那次重试是在**残留之上
          接着输**，实测读回出现 23 / 28 字符这种叠加值（期望只有 13 字符），
          最后把一串垃圾账号提交上去 → 门户回「账号不存在」。
          这就是用户看到的"点登录没成功"的真凶之一。
        """
        self._select_all_delete()
        sleep_cancelable(0.12)
        r = self.rect(selector) or {}
        if not (r.get("value") or ""):
            return True
        # 键盘没清干净 → 用 JS 清空（只清空，绝不改成别的值）
        try:
            self.js("var e = __q(%s); if(e){ e.value = '';"
                    " e.dispatchEvent(new Event('input', {bubbles:true}));"
                    " e.dispatchEvent(new Event('change', {bubbles:true})); }"
                    " return true;" % json.dumps(selector), timeout=8)
            sleep_cancelable(0.12)
            r = self.rect(selector) or {}
            return not (r.get("value") or "")
        except Exception:
            return False

    def type_text(self, selector, text, label=None, delay_ms=55, tries=3):
        """逐字键入。★ 带「回读校验 + 重试 + 降级」，因为实测会出现写不进去的情况。

        实测（2026-10-11 自服务登录页）：同样的逐字流程，在「刚复用已开的浏览器实例」
        那一次会整段写不进去（回读为空），而 focus 检查却是通过的 —— 属于窗口/页面
        尚未就绪的偶发丢键。只按下键不看回读，就会把「没输进去」当成「输好了」，
        然后静默地提交一个空表单。所以这里必须回读确认。
        三次都写不进时，降级用 Input.insertText（仍然走真实输入通道，不是直接改 value）。
        """
        label = label or selector
        got = ""
        check_cancel("输入文字")          # ★ v4.4：可随时「停止」
        for attempt in range(1, max(1, int(tries)) + 1):
            self.click(selector, label)
            sleep_cancelable(0.15)
            # 校验焦点真的落在这个输入框上（窗口小、元素被遮挡时可能出现落空）
            try:
                focused = self.js(
                    "var e = __q(%s); var a = document.activeElement;"
                    "return !!(e && a && (e === a || e.contains(a) || a.contains(e)));"
                    % json.dumps(selector), timeout=10)
            except Exception:
                focused = True
            if not focused:
                self.emit("    · 点击后焦点没落到目标上，改用 JS 聚焦兜底")
                try:
                    self.js("var e = __q(%s); if(e){ e.focus(); if(e.setSelectionRange){"
                            " e.setSelectionRange(0, e.value.length); } } return !!e;"
                            % json.dumps(selector), timeout=10)
                except Exception:
                    pass
            self._hard_clear(selector)          # ★ v4.5：清空并**确认**清干净了
            for ch in text:
                self._key_down_up(ch)
                sleep_cancelable(max(delay_ms, 1) / 1000.0)
            # ★ 回读实际写进去的值（不回读就可能把「没输进去」当成功）
            r = self.rect(selector)
            got = (r or {}).get("value", "")
            if got == text:
                return got
            # ★ v4.5：不等——先复核一次再判失败。
            #   最后几个键事件、以及页面自己的 JS 可能还在路上，这时候读到的
            #   长度会偏短；旧代码据此判定"没写进去"并立刻重打，于是内容叠加。
            #   （只在**已经不符**时才多等这 0.35 秒，正常一次就过，不影响速度。）
            sleep_cancelable(0.35)
            r2 = self.rect(selector)
            got2 = (r2 or {}).get("value", "")
            if got2 == text:
                return got2
            got = got2
            if attempt < tries:
                self.emit("    · 输入框回读不符（期望 %d 字符、实得 %d 字符），清空后重试第 %d 次"
                          % (len(text), len(got or ""), attempt + 1))
                sleep_cancelable(0.4)
        # 逐字始终不成功 → 降级一次性写入（仍走输入通道，不是直接改 value）
        self.emit("    · 逐字键入始终写不进去，降级用输入法通道一次性写入")
        try:
            self.click(selector, label)
            sleep_cancelable(0.15)
            self._hard_clear(selector)          # ★ v4.5：别在残留垃圾上叠加
            self.cdp.call("Input.insertText", {"text": text}, timeout=12)
            sleep_cancelable(0.2)
            r = self.rect(selector)
            got = (r or {}).get("value", "")
        except Exception as e:
            self.emit("    · 降级写入也失败：%s" % e)
        return got

    # ---------- 下拉框 ----------
    def select_carrier(self, selector, value):
        body = JS_SET_CARRIER % (json.dumps(selector), json.dumps(value))
        return self.js(body, timeout=12)

    # ---------- 导航与计时 ----------
    def navigate(self, url, timeout=15):
        """打开一个地址并等它可用。

        ★ 为什么不只用 Page.loadEventFired：
          断网/被拦截时那个事件经常根本不触发，于是这里会**干等满 timeout**
          （实测 --relogin 就卡死在这里）。改成轮询 document.readyState，
          一旦页面可读了就立刻返回 —— 离线时也能几百毫秒内拿到结果。
        """
        self.cdp.clear_events()
        t0 = time.time()
        nav_err = ""
        # ★ CDP 的 Page.navigate 在某些网络状态下自己会阻塞很久（实测黑洞地址会卡满
        #   15 秒）。所以给它一个较短的超时，超时了也不放弃 —— 继续往下轮询当前文档。
        try:
            res = self.cdp.call("Page.navigate", {"url": url},
                                timeout=min(10.0, max(4.0, timeout / 3.0)))
            if res.get("errorText"):
                nav_err = res["errorText"]
        except Exception as e:
            nav_err = "%s: %s" % (type(e).__name__, e)

        if nav_err and nav_err.startswith("net::ERR_UNSAFE"):
            return {"ok": False, "sec": time.time() - t0, "err": nav_err,
                    "href": url, "timeout": False, "title": ""}

        deadline = t0 + timeout
        info = {}
        seen_url = False
        while time.time() < deadline:
            check_cancel("打开网页")      # ★ v4.4：这一轮随时可以被「停止」掐掉
            # 剩余时间不多时就不再多等 —— info() 本身是 CDP 调用，页面忙时会阻塞，
            # 必须给它一个短超时，否则会把整个 deadline 冲掉（实测会超到 19 秒）。
            left = deadline - time.time()
            q = min(2.5, max(0.4, left + 0.8))
            # 只要 load 事件到了就提前收工（非阻塞检查）
            if self.cdp.wait_event("Page.loadEventFired", 0.0) is not None:
                info = self.info(timeout=q)
                return {"ok": True, "sec": time.time() - t0, "timeout": False, "err": "",
                        "href": info.get("href", url), "title": info.get("title", "")}
            info = self.info(timeout=q)
            ready = (info.get("ready") or "").lower()
            href = info.get("href") or ""
            if href and href != "about:blank":
                seen_url = True
            # 文档已经可读（interactive/complete）就算加载完
            if seen_url and ready in ("interactive", "complete"):
                # 再宽限一点，让脚本把内容渲染出来
                sleep_cancelable(0.25)
                info = self.info(timeout=min(3.0, max(0.5, deadline - time.time() + 1.0)))
                return {"ok": True, "sec": time.time() - t0, "timeout": False, "err": "",
                        "href": info.get("href", url), "title": info.get("title", "")}
            sleep_cancelable(0.12)

        info = info or {}
        why = nav_err or ("等了 %ss 页面仍未就绪" % timeout)
        return {"ok": False, "sec": time.time() - t0, "timeout": True,
                "err": why, "href": info.get("href", url), "title": info.get("title", "")}

    def probe(self, portal_host="10.2.5.251"):
        try:
            return self.js(JS_PROBE % json.dumps(portal_host), timeout=12) or {}
        except Exception:
            return {}

    def clear_cookies(self):
        """清掉这个自动化 profile 里的 cookie。

        ★ 用途：门户会按 cookie 决定"给你看登录页还是注销页"。
          实测（2026-10-11）同一条 a79.htm 地址：curl（无 cookie）拿到「上网登录页」，
          而带着上一次会话 cookie 的自动化浏览器拿到的是「注销页」。
          所以在"要登录页却拿到注销页"时清一次 cookie，能逼门户吐出真正的登录页。
          这个 profile（%LOCALAPPDATA%\\CampusNetUI\\browser-profile）是本工具专用的，
          清 cookie 不会影响你平时用的 Edge。
        """
        try:
            self.cdp.call("Network.enable", {}, timeout=8)
        except Exception:
            pass
        try:
            self.cdp.call("Network.clearBrowserCookies", {}, timeout=8)
            return True
        except Exception:
            return False

    def viewport(self):
        try:
            return self.js("return {w: window.innerWidth, h: window.innerHeight};", timeout=8)
        except Exception:
            return {}

    def ensure_window_size(self, w=1280, h=900):
        """把浏览器窗口调成正常大小 —— 页面元素各就各位，点起来跟人工看到的一致。"""
        try:
            info = self.cdp.call("Browser.getWindowForTarget", {}, timeout=8)
            wid = info.get("windowId")
            if wid is None:
                return False
            self.cdp.call("Browser.setWindowBounds",
                          {"windowId": wid,
                           "bounds": {"windowState": "normal", "width": int(w), "height": int(h)}},
                          timeout=8)
            sleep_cancelable(0.4)
            return True
        except Exception:
            return False

    def find_confirm_button(self):
        try:
            return self.js(JS_FIND_CONFIRM, timeout=10)
        except Exception:
            return None


# ======================================================================
#  四、浏览器管理
# ======================================================================
def find_browser(cfg):
    if cfg.get("browser") and os.path.exists(cfg["browser"]):
        return cfg["browser"]
    for p in BROWSER_CANDIDATES:
        if os.path.exists(p):
            return p
    raise RuntimeError("没找到 Edge 或 Chrome，请在配置里指定 browser 路径")


def port_open(host, port, timeout=0.6):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True
    except Exception:
        return False
    finally:
        try:
            s.close()
        except Exception:
            pass


def port_pid(port):
    """返回正在监听该端口的进程 PID；找不到返回 None。

    用途：上一轮运行如果异常退出，可能在这个调试端口上留下一个卡死的 Edge，
    下一次启动就会连上它、然后卡在 Page.enable 超时。必须先把它清掉。
    """
    try:
        r = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True,
                           encoding="gbk", errors="replace", timeout=12,
                           creationflags=subprocess.CREATE_NO_WINDOW)
    except Exception:
        return None
    for line in (r.stdout or "").splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0].upper() == "TCP" and parts[3].upper() == "LISTENING":
            if parts[1].endswith(":" + str(port)):
                try:
                    return int(parts[4])
                except Exception:
                    pass
    return None


def kill_pid(pid, timeout=15):
    """结束一个进程树。返回**真实结果**。

    ★ 2026-10-11：旧版这里不管 taskkill 成功失败都 `return True` ——
      于是 close(shutdown=True) 一边打印"已关闭"，一边什么都没关掉（实测复现）。
      判断依据必须是 taskkill 自己的退出码，不是"我没抛异常"。
    """
    try:
        r = subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        return r.returncode == 0
    except Exception:
        return False


def pid_name(pid):
    """取进程的镜像名（小写，如 msedge.exe）。取不到返回空串。"""
    try:
        kw = {}
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            kw["creationflags"] = subprocess.CREATE_NO_WINDOW
        r = subprocess.run(["tasklist", "/FI", "PID eq %d" % int(pid), "/FO", "CSV", "/NH"],
                           capture_output=True, timeout=12, **kw)
        txt = (r.stdout or b"").decode("gbk", "replace").strip()
        if not txt or txt.startswith("信息") or "No tasks" in txt:
            return ""
        return txt.split(",")[0].strip().strip('"').lower()
    except Exception:
        return ""


# 只允许结束这两种镜像名的进程 —— 其它进程一律不碰。
BROWSER_IMAGE_NAMES = ("msedge.exe", "chrome.exe")


def kill_browser_pid(pid, timeout=15):
    """结束一个**浏览器**进程树，返回 (是否成功, 说明)。

    ★ 2026-10-11 加这道闸门的原因：用户明确说过那个 Edge 窗口"是我在用"。
      所以哪怕调试端口被别人占了，也**只认 Edge/Chrome 的镜像名** ——
      绝不凭一个 PID 数字就去结束可能是别的东西的进程。
    """
    if not pid:
        return False, "无 PID"
    name = pid_name(pid)
    if name and name not in BROWSER_IMAGE_NAMES:
        return False, "PID %d 是 %s，不是浏览器 → 拒绝结束" % (pid, name)
    ok = kill_pid(pid, timeout=timeout)
    if not ok:
        # ★ 2026-10-12 实测（v4.4 收尾日志里抓到的假警报，连续两次都撞上）：
        #   「未关闭 msedge.exe(PID=…)」/「未关闭 镜像名未知(PID=…)」，
        #   可复核时 9333 已释放、进程列表里也查不到它。
        #   原因是 Chromium 在**关掉最后一页之后会自己开始退出**，我们恰好在这个
        #   几十毫秒的窗口里 taskkill —— 拿到非零退出码（进程已不存在时是 rc=128），
        #   于是把"已经达成的目标"记成了"没关掉"，白吓人。
        #   ⇒ 判定必须以**事实**为准：杀完再确认一次进程到底还在不在。
        if not pid_name(pid):
            return True, "%s(PID=%d) 已自行退出" % (name or "浏览器", pid)
    return ok, "%s(PID=%d)" % (name or "镜像名未知", pid)


def wait_port(port, seconds):
    end = time.time() + seconds
    while time.time() < end:
        check_cancel("等浏览器启动")      # ★ v4.4：可随时「停止」
        if port_open("127.0.0.1", port):
            return True
        sleep_cancelable(0.4)
    return False


# ★ 2026-10-11：连**本机调试端口**的 HTTP 一律绕过代理。
#   本机装着代理（Clash / 游戏加速器 / 沙箱），而 urllib 默认会读环境变量里的
#   HTTP(S)_PROXY —— 于是连 127.0.0.1 也被送进代理，实测回 **502 Bad Gateway**。
#   调试端口只可能在自己机器上，绕开代理绝对安全，且能免疫这类环境差异。
_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_call(port, path, method="GET", timeout=5):
    """请求 DevTools 的 HTTP 接口，返回 (状态码, 响应文本)。响应不是 JSON 也不报错。

    为什么需要它：`/json/close/<id>` 这类接口返回的是纯文本（"Target is closing"），
    走 http_json 会因为 json.loads 失败而把"其实已经成功"判成失败。
    """
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), method=method)
    try:
        r = _NO_PROXY_OPENER.open(req, timeout=timeout)
        body = (r.read() or b"").decode("utf-8", "replace")
        return getattr(r, "status", 200) or 200, body
    except urllib.error.HTTPError as e:
        try:
            body = (e.read() or b"").decode("utf-8", "replace")
        except Exception:
            body = ""
        return int(e.code), body


def http_json(port, path, method="GET", timeout=5):
    code, body = http_call(port, path, method=method, timeout=timeout)
    if code >= 400:
        raise RuntimeError("DevTools HTTP %s for %s（%s）" % (code, path, body.strip()[:60]))
    return json.loads(body)


def page_ws_url(port, wait=25):
    end = time.time() + wait
    while time.time() < end:
        try:
            targets = http_json(port, "/json/list")
        except Exception:
            sleep_cancelable(0.5)
            continue
        pages = [t for t in targets
                 if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
        real = [p for p in pages if not (p.get("url") or "").startswith("devtools://")]
        if real:
            return real[0]["webSocketDebuggerUrl"]
        if pages:
            return pages[0]["webSocketDebuggerUrl"]
        try:
            http_json(port, "/json/new?about:blank", method="PUT")
        except Exception:
            sleep_cancelable(0.5)
    raise RuntimeError("拿不到浏览器页面句柄（调试端口 %d 无 page target）" % port)


class Browser(object):
    def __init__(self, cfg, emit=print):
        self.cfg = cfg
        self.emit = emit
        self.proc = None
        self.cdp = None
        self.page = None
        self.we_launched = False
        # ★ 本程序自己那一页的 DevTools target id —— 收尾时**只关这一页**，
        #   浏览器窗口里用户自己的标签页一概不碰（见 close_our_tab()）。
        self.tab_id = ""

    def ensure(self, _retry=True):
        if self.cdp is not None and not self.cdp.dead and self.page is not None:
            return
        port = int(self.cfg.get("debug_port", 9333))
        exe = find_browser(self.cfg)
        profile = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                               "CampusNetUI", "boot-profile" if self.cfg.get("_boot_browser") else "browser-profile")
        if not port_open("127.0.0.1", port):
            args = [
                exe,
                "--no-proxy-server",  # 仅自动化浏览器直连
                "--remote-debugging-port=%d" % port,
                "--user-data-dir=%s" % profile,
                "--remote-allow-origins=*",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-session-crashed-bubble",
                "--disable-features=Translate,msEdgeTranslate,msEdgeSidebarV2",
                "--window-size=%s" % self.cfg.get("window_size", "1400,1000"),
                "--window-position=60,30",
                "--new-window",
                "about:blank",
            ]
            if self.cfg.get("headless"):
                args.insert(1, "--headless=new")
                args.insert(2, "--disable-gpu")
            self.emit("启动浏览器：%s" % os.path.basename(exe))
            self.proc = subprocess.Popen(args, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, close_fds=True)
            self.we_launched = True
            if not wait_port(port, 35):
                raise RuntimeError("浏览器调试端口 %d 没打开（可能已有同一配置的浏览器在运行，"
                                   "请先关掉它再试）" % port)
        else:
            self.emit("复用已打开的自动化浏览器（调试端口 %d）" % port)

        # ★ 连上去（这一步要能扛住「端口上有残留的卡死浏览器」）
        try:
            ws_url = page_ws_url(port)
            # ★ 记下"我们自己那一页"的 target id（ws 地址末段就是它）。
            #   收尾时只关它 —— 浏览器窗口里用户自己开的标签页一个都不动。
            self.tab_id = ws_url.rsplit("/", 1)[-1] if "/devtools/page/" in ws_url else ""
            cdp = CDP(WSClient(ws_url))
            cdp.call("Page.enable", timeout=10)
            cdp.call("Runtime.enable", timeout=10)
            try:
                cdp.call("Page.setLifecycleEventsEnabled", {"enabled": True}, timeout=8)
            except Exception:
                pass
        except Exception as e:
            if not _retry:
                raise
            self.emit("调试端口 %d 上的浏览器没有响应（%s）" % (port, e))
            self.emit("  它在上一轮异常退出时可能卡死了 —— 自动清掉重来。")
            pid = port_pid(port)
            if pid:
                self.emit("  结束卡死的浏览器进程 PID=%d …" % pid)
                k_ok, k_name = kill_browser_pid(pid)
                self.emit("    %s %s" % ("已结束" if k_ok else "未能结束", k_name))
            else:
                self.emit("  没找到占用进程，直接重试。")
            # 等端口真正释放
            end = time.time() + 12
            while time.time() < end and port_open("127.0.0.1", port):
                sleep_cancelable(0.5)
            self.cdp = None
            self.page = None
            self.proc = None
            self.tab_id = ""
            self.we_launched = False
            return self.ensure(_retry=False)

        self.cdp = cdp
        self.page = Page(cdp, emit=self.emit)
        # 让窗口有正常尺寸（默认可能偏小，会导致元素被挤到可视区之外）
        size = str(self.cfg.get("window_size", "1280,900")).split(",")
        try:
            w, h = int(size[0]), int(size[1])
        except Exception:
            w, h = 1280, 900
        if self.page.ensure_window_size(w, h):
            vp = self.page.viewport()
            self.emit("浏览器可视区：%sx%s" % (vp.get("w"), vp.get("h")))

    def running(self):
        """自动化浏览器现在到底活着没有（= 调试端口在不在监听）。

        ★ 2026-10-11 v4.1 补：加它的原因是实测发现一句**假日志** ——
          开机自启动"已经能上网、连浏览器都没启动"就直接退出，收尾却照样打印
          「关闭整个自动化浏览器」。明明什么都没开，却说关掉了一个浏览器，
          这种"照着模板喊口号"的日志比不打印更坏（排查时会把人带偏）。
          所以先问一句"有东西可关吗"，有才喊。
        """
        try:
            return port_open("127.0.0.1", int(self.cfg.get("debug_port", 9333)))
        except Exception:
            return False

    def open_tab_ids(self):
        """当前浏览器里还剩哪些页面标签（target id 列表）。问不到返回 None。

        收尾时用它判断两件事：① 我们那一页是不是**真的**关掉了；② 还剩不剩别的页面。
        ★ `/json/close/<id>` 的返回是 "Target is closing" —— 只是"正在关"，
          紧接着数页面数会**数得到自己**（实测就栽在这：空壳分支一直不触发）。
          所以要拿 id 列表轮询，等它真的从列表里消失。
        返回 None 表示**问不到** —— 调用方必须当作"别动手"，不能当成空。
        """
        try:
            port = int(self.cfg.get("debug_port", 9333))
            return [t.get("id") for t in http_json(port, "/json/list")
                    if t.get("type") == "page"]
        except Exception:
            return None

    def close_our_tab(self):
        """只关掉**本程序自己打开的那一页**，返回 (是否发出关闭请求, 说明)。

        ★ 2026-10-11（用户澄清"浏览器活动是我在用"之后的定稿）：
          验证成功后要收掉的只是"验证网站那一页"，**不是**用户的浏览器。
          用 DevTools 的 `/json/close/<targetId>` 按 **我们自己记下的 target id** 关：

            · 那个窗口里若还有用户别的标签页 → 只少掉我们这一页，窗口照旧开着；
            · 若那个窗口就我们这一页        → Edge 自己会把空窗口收掉
              （这是浏览器的正常行为，我们**不去 taskkill 任何进程**）。

          这条路径全程不动进程、不动别的标签页，所以不存在误伤。
        """
        port = int(self.cfg.get("debug_port", 9333))
        tid = getattr(self, "tab_id", "") or ""
        if not tid:
            return False, "没记下自己那一页的 id（可能不是我们打开的浏览器）"
        try:
            code, body = http_call(port, "/json/close/%s" % tid, timeout=6)
            ok = code < 400
            return ok, "HTTP %s %s" % (code, (body or "").strip()[:40])
        except Exception as e:
            return False, "%s: %s" % (type(e).__name__, e)

    def close(self, shutdown=False):
        graceful = shutdown and self.we_launched and self.cdp is not None
        if graceful:
            try:
                self.cdp.call("Browser.close", {}, timeout=1.5)
            except Exception:
                # 浏览器可能在应答前关闭调试连接，以端口状态为准。
                pass
        try:
            if self.cdp:
                self.cdp.close()
        except Exception:
            pass
        self.cdp = None
        self.page = None
        if not shutdown:
            return
        if graceful:
            until = time.monotonic() + 2
            while time.monotonic() < until:
                if not self.running():
                    self.proc = None
                    self.we_launched = False
                    self.emit("  自动化浏览器已正常退出")
                    return
                time.sleep(0.1)
        port = int(self.cfg.get("debug_port", 9333))
        # ★ 2026-10-11 实测到的真 bug（旧版一直是坏的）：
        #   Popen 返回的 pid 是**启动器**进程，它把真正的浏览器拉起来后自己就退了
        #   （实测 6 秒后 poll() 已返回 0）。拿这个 pid 去 taskkill 只会得到
        #   `错误: 没有找到进程` (rc=128)，紧接着 close() 却把 killed 置成 True →
        #   于是"报了关闭，其实什么都没关"（现象：日志说关了，9333 仍在监听、进程还在）。
        #   真正该结束的是**监听调试端口的那个进程**，所以：端口 PID 优先，启动器 PID 兜底。
        pids = []
        own = port_pid(port)
        if own:
            pids.append(own)
        if self.proc is not None and self.proc.pid and self.proc.pid not in pids:
            pids.append(self.proc.pid)
        for pid in pids:
            # 启动器进程退出得很快 —— 已经不存在的 PID 就别报"未关闭"来误导人
            if not pid_name(pid):
                continue
            ok, name = kill_browser_pid(pid)
            self.emit("  %s %s" % ("已关闭自动化浏览器" if ok else "未关闭", name))
        self.proc = None
        self.we_launched = False
        # 复核：端口真的不再监听才算数（旧版就是缺了这一步才"假关闭"）
        end = time.time() + 10
        while time.time() < end and port_open("127.0.0.1", port):
            sleep_cancelable(0.4)
        if port_open("127.0.0.1", port):
            again = port_pid(port)
            if again:
                ok2, name2 = kill_browser_pid(again)
                self.emit("  %s %s（补一刀）" % ("已关闭" if ok2 else "仍未关闭", name2))
                sleep_cancelable(1.2)
            if port_open("127.0.0.1", port):
                self.emit("  ⚠ 调试端口 %d 仍被占用 —— 本次不再强杀，请手工确认。" % port)


# ======================================================================
#  五、业务逻辑
# ======================================================================
def proxy_hint(error=""):
    if re.search(r"ERR_(?:PROXY|TUNNEL|SOCKS|NO_SUPPORTED_PROXIES)", error):
        return "浏览器报告代理连接失败，请检查代理客户端或临时关闭代理后重试。"
    sources = []
    if any(os.environ.get(k) for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")):
        sources.append("环境变量代理")
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as key:
            for name, label in (("ProxyEnable", "系统代理"), ("AutoConfigURL", "自动配置脚本")):
                try:
                    if winreg.QueryValueEx(key, name)[0]:
                        sources.append(label)
                        if name == "ProxyEnable":
                            server = winreg.QueryValueEx(key, "ProxyServer")[0]
                            for addr, port in re.findall(r"(localhost|127\.0\.0\.1):(\d+)", server):
                                if 0 < int(port) <= 65535 and not port_open(addr, int(port), timeout=0.4):
                                    return "系统代理已启用，但本机代理端口 %s 无响应。请启动代理客户端或关闭系统代理后重试。" % port
                except OSError:
                    pass
    except (ImportError, OSError):
        pass
    if sources:
        return "未跳转到校园网登录页，检测到%s。请检查代理或 VPN 是否影响校园网直连。" % "、".join(sources)
    return ""


class CampusNet(object):
    proxy_warning = ""

    def check_proxy(self, error=""):
        hint = proxy_hint(error)
        if hint and hint != self.proxy_warning:
            self.emit("⚠ " + hint)
            self.proxy_warning = hint


    def __init__(self, cfg, emit):
        self.cfg = cfg
        self.emit = emit
        self.browser = Browser(cfg, emit)
        self.last_state = None   # 最近一次门户页面识别结果 (kind, info)
        self.portal_query = {}   # AC 自己给的登录页参数（wlanuserip/wlanacname/mac…）

    # ---------- 工具 ----------
    def _page(self):
        self.browser.ensure()
        return self.browser.page

    def finish(self, keep_open=False, why=""):
        """跑完之后的收尾。返回是否真的收掉了什么。

        ★ 2026-10-11 定稿（用户要求「验证成功后自动把验证网站关闭」，
          并随后澄清「浏览器活动是我在用」）：

          要关的是**「验证网站」那一页**，不是用户的浏览器。所以分三档：

          ① 默认档 —— 只关掉**本程序自己那一页**（DevTools /json/close 按 target id）
             · 那个窗口里若还有用户的标签页 → 只少我们这一页，窗口照旧；
             · 若那个窗口就我们这一页        → Edge 自己收掉空窗口（浏览器行为，
               全程不 taskkill 任何进程）。
          ② 什么都不关 —— keep_open=True（失败需人工接管）/ keep_browser=true（调试）
          ③ 激进档 —— close_browser_on_success=true（默认 **false**）
             连浏览器进程一起结束（只认 Edge/Chrome 的镜像名）。
             仅建议无人值守场景打开 —— 它会关掉整个浏览器，包括用户自己开的页面。
        """
        if keep_open or self.cfg.get("keep_browser"):
            self.browser.close(shutdown=False)
            return False
        if self.cfg.get("close_browser_on_success"):
            # ★ 有东西可关才喊 —— 没启动过浏览器时保持安静（见 Browser.running 的说明）
            if self.browser.running():
                self.emit("  → %s，关闭整个自动化浏览器（close_browser_on_success=true）。"
                          % (why or "验证通过"))
                self.browser.close(shutdown=True)
            return True
        ok, note = self.browser.close_our_tab()
        if ok:
            self.emit("  → %s，已自动关掉验证网站那一页（浏览器与你的其它标签页不受影响）。"
                      % (why or "验证通过"))
        else:
            self.emit("  → %s（验证页自动关闭没成功：%s）" % (why or "验证通过", note))
        self.browser.close(shutdown=False)
        # ★ 空壳收尾（2026-10-11 实测补上）：
        #   关掉我们那一页之后，如果整个浏览器**一个页面都不剩**，它就是个空壳 ——
        #   无头模式下尤其明显：没有"窗口"可关，进程会继续悬着占住调试端口
        #   （实测：日志说关了，9333 仍在监听）。
        #   反过来，只要里面还有页面（= 你自己的标签页），**一律不碰**。
        #
        #   ⚠ 这里必须**轮询等它真的关掉**：/json/close 只回 "Target is closing"，
        #     立刻查页面列表还查得到我们自己 → 空壳分支永远不会触发（实测踩到）。
        #     查到"我们那一页已从列表消失"就立刻停，不会白等；
        #     问不到列表（None）时什么都不做。
        if ok:
            tid = getattr(self.browser, "tab_id", "") or ""
            left = None
            end = time.time() + 5
            while True:
                ids = self.browser.open_tab_ids()
                if ids is None:                      # 问不到 → 不动手
                    break
                if tid not in ids:                   # 我们那一页真的关掉了
                    left = ids
                    break
                if time.time() >= end:               # 等超时了，按现状处置
                    left = ids
                    break
                sleep_cancelable(0.4)
            if left == []:
                self.emit("  该窗口已无任何页面 —— 顺手关掉这个空的自动化浏览器。")
                self.browser.close(shutdown=True)
        return ok

    def password(self):
        raw = self.cfg.get("password_b64") or ""
        try:
            return base64.b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8")
        except Exception:
            return ""

    def full_account(self):
        return "%s%s" % (self.cfg.get("account", ""), self.cfg.get("carrier", ""))

    def prepare_network(self):
        """有线直接沿用现有链路；无线先接入指定热点并获取校园网 IPv4。"""
        if not self.cfg.get("wireless", False):
            self.emit("连接方式：有线网络，直接开始校园网探测")
            return local_ipv4(str(self.cfg.get("portal_host") or "10.2.5.251"))
        return ensure_wifi_connected(self.cfg, self.emit)

    def sniff(self):
        """判别当前是门户的哪一张页面。返回 (kind, info)。

        ★ 实测（2026-10-11，本机在线时把四张页面全打开看了一遍）：
          门户的 UI 只有三类，且"已在线"和"刚认证成功"几乎画成同一张：
            有登录框(学号+密码+登录钮)          → login     未认证，需要登录
            有注销按钮(input[name=logout])      → loggedin  已在线（标题可能是
                                                 「注销页」也可能是「登录成功页」，
                                                 两者都带 "您已经成功登录。" 文案）
            标题「信息页」                       → fail      认证被拒（带错误提示）
        ⚠ 所以绝不能拿"正文里有没有『成功』"当判据 —— 注销页正文里也有这句话。
        """
        # 单次查询给 6 秒就够（页面忙时它会阻塞，给太长会把轮询拖慢）
        info = self._page().info(timeout=6) or {}
        title = (info.get("title") or "").strip()
        html = info.get("html") or ""
        body = (info.get("body") or "")

        # ★ 顺手把门户记录的「本机 MAC」记下来：注销页里有 olmac='30560f7de121'，
        #   这是 AC 自己记下来的值，比在本机猜网卡可靠。等下拼真实登录页要用。
        if "olmac" in html:
            m = re.search(r"olmac\s*=\s*'([0-9A-Fa-f]{12})'", html)
            if m:
                remember_portal_mac(m.group(1))

        if info.get("hasAccount") and info.get("hasSubmit"):
            return "login", info
        if info.get("hasLogout"):
            return "loggedin", info
        # ★ 门户会话失效页（"页面已失效"/"请重新登录"）—— 实测在**异常会话**下点注销会出现，
        #   这种页面既没有登录框也没有注销按钮，必须单独识别，否则会被当成 other 白等。
        if any(k in title for k in ("失效", "已过期")) \
                or any(k in body for k in ("页面已失效", "已失效", "会话超时",
                                           "请重新登录", "重新认证", "登录已过期")):
            return "expired", info
        if title == "信息页" or "Dr.COMWebLoginID_2" in html:
            return "fail", info
        if title in ("注销页", "登录成功页") or "Dr.COMWebLoginID_1" in html \
                or "Dr.COMWebLoginID_3" in html:
            # 标题说是门户在线页，但注销按钮没渲染出来 → 仍按已在线处理
            return "loggedin", info
        if title == "上网登录页" or "Dr.COMWebLoginID_0" in html:
            return "login", info
        return "other", info

    def wait_login_form_ready(self, timeout=6.0):
        """等登录表单**真的可用**（学号框 + 登录按钮都已渲染）再动手。返回是否可用。

        ★ v4.5。它替代的是几处写死的 `sleep 1.2 / 1.5 秒`：
          · 一就绪立刻返回（实测正常 0.25～0.5 秒）→ 比固定 sleep 更快；
          · 而固定 sleep 又"猜不准"—— 10:57 那次失败就是页面刚导航完、
            表单还没渲染齐就开始输入，Ctrl+A 和逐字键入全被丢掉，
            回读读到 0 字符 → 重试 → 叠加成 23/28 字符的垃圾值 → 门户回「账号不存在」。
          等"元素存在"而不是"等够时间"，两头都占。
        """
        end = time.time() + max(0.0, float(timeout))
        info = {}
        while True:
            check_cancel("等登录表单就绪")
            try:
                info = self._page().info(timeout=6) or {}
            except Exception:
                info = {}
            if info.get("hasAccount") and info.get("hasSubmit"):
                return True
            # 页面已经渲染成「注销页」→ 它本来就没有登录框，等满 6 秒没意义
            if info.get("hasLogout"):
                return False
            if time.time() >= end:
                return bool(info.get("hasAccount"))
            sleep_cancelable(0.25)

    def wait_for_login_page(self, seconds, grace=1.0):
        """等登录页跳出。

        ★ 提前退出：如果已经过了 grace 秒、页面既不是门户页、也没有登录框，
          说明根本没被拦截 —— 本机本来就能上外网，没必要把 22 秒等满。
        """
        start = time.time()
        end = start + seconds
        portal_host = self.cfg.get("portal_host", "10.2.5.251")
        last = ("other", {})
        while time.time() < end:
            check_cancel("等登录页")      # ★ v4.4：可随时「停止」
            try:
                kind, info = self.sniff()
            except Exception:
                kind, info = "other", {}
            last = (kind, info)
            if kind in ("login", "loggedin", "fail", "expired"):
                return last
            href = info.get("href", "") or ""
            if info.get("errPage") or href.startswith("chrome-error:"):
                return last
            if kind == "other" and (time.time() - start) > grace and portal_host not in href:
                return last
            sleep_cancelable(0.5)
        return last

    def wait_portal_result(self, seconds):
        """等门户自己在提交后给出的结果页：loggedin=通过，fail=被拒。"""
        end = time.time() + seconds
        last = ("other", {})
        while time.time() < end:
            check_cancel("等门户结果")    # ★ v4.4：可随时「停止」
            try:
                kind, info = self.sniff()
            except Exception:
                kind, info = "other", {}
            last = (kind, info)
            if kind in ("loggedin", "fail"):
                return last
            sleep_cancelable(0.5)
        return last

    # ---------- 真实外网复核（唯一成功判据） ----------
    # 浏览器网络错误页的标题特征（Chromium 各版本措辞不同，列全一点）
    ERR_TITLES = (
        "连接到网络", "无法访问此网站", "无法访问此页面", "找不到服务器", "找不到",
        "连接已重置", "网页无法打开", "网络连接错误", "连接超时", "响应超时",
        "您的连接不是私密连接", "此网站无法提供安全连接", "隐私设置错误",
        "This site can", "No internet", "Server not found", "Privacy error",
        "refused to connect", "isn't available",
    )

    def _err_page_reason(self, info, nav):
        """返回非 None 字符串 = 这是浏览器错误页，不是真网站。"""
        if info and info.get("errPage"):
            return "是浏览器错误页（%s）" % ((nav.get("title") or info.get("title") or "?")[:30])
        title = (nav.get("title") or (info or {}).get("title") or "").strip()
        for k in self.ERR_TITLES:
            if k and k in title:
                return "是浏览器错误页（标题：%s）" % title[:40]
        href = nav.get("href") or (info or {}).get("href") or ""
        if href.startswith("chrome-error://") or href.startswith("edge-error://"):
            return "跳到了浏览器的错误页"
        return None

    def verify(self, url=None, label=""):
        """真实外网复核 —— 唯一成功判据。

        ★ 2026-10-11 实战修正：
          ① 只看 navigate 的 ok 会把**浏览器错误页**（"连接到网络"/ERR_CONNECTION…）
             当成打开成功 —— 错误页的 readyState 同样是 complete，实测日志里
             「✓ 打开成功 4.98 秒（标题：连接到网络）」就是这样骗过判定的。
          ② 单站点会因缓存/个例造成假象：默认改成**一组站点**，任一站真能打开才算成功。
        """
        check_cancel("验证外网")      # ★ v4.4：最先做的就是这个 —— 按了停止就别再取配置了
        cfg = self.cfg
        if url:
            urls = [url]
        else:
            urls = cfg.get("test_urls") or [cfg.get("test_url", DEFAULT_TEST_URL)]

        last_detail = "没有可测试的站点"
        last_sec = None
        for u in urls:
            check_cancel("验证外网")      # ★ v4.4：可随时「停止」
            page = self._page()
            self.emit("  打开 %s 验证…" % u)
            nav = page.navigate(u, timeout=int(cfg.get("nav_timeout", 45)))
            sec = nav.get("sec")
            if not nav.get("ok"):
                last_detail = "%s 打不开（%s）" % (u, nav.get("err") or "加载超时")
                last_sec = sec
                self.emit("    ✗ %s" % last_detail)
                continue
            info = page.info(timeout=8) or {}
            # ① 浏览器错误页？（假成功的主要来源）
            why = self._err_page_reason(info, nav)
            if why:
                last_detail = "%s %s" % (u, why)
                last_sec = sec
                self.emit("    ✗ %s" % last_detail)
                continue
            # ② 被校园网拦截、又跳回门户登录页？
            try:
                pr = page.probe(cfg.get("portal_host", "10.2.5.251"))
            except Exception:
                pr = {}
            if pr.get("hijacked"):
                last_detail = "%s 被校园网拦截并跳回登录页（%s）" % (u, pr.get("href", ""))
                last_sec = sec
                self.emit("    ✗ %s" % last_detail)
                continue
            actual = urllib.parse.urlsplit(info.get("href") or nav.get("href") or "")
            expected = urllib.parse.urlsplit(u)
            if actual.hostname != expected.hostname or actual.scheme not in ("http", "https"):
                last_detail = "外网验证被重定向到其他站点"
                last_sec = sec
                continue
            # ③ 打开后连标题都没有 —— 空白页，不算成功
            if not (nav.get("title") or info.get("title") or "").strip():
                last_detail = "%s 打开后没有标题（疑似空白页）" % u
                last_sec = sec
                self.emit("    ✗ %s" % last_detail)
                continue
            self.emit("  ✓ %s 打开成功，耗时 %.2f 秒（标题：%s）"
                      % (u, sec, (nav.get("title") or "")[:40]))
            return True, sec, "打开成功 %.2f 秒（%s）" % (sec, u)
        return False, last_sec, last_detail

    # ---------- 登录（真点按钮） ----------
    def _type_checked(self, selector, want, label, cfg, mask=False):
        """输入并**确认真的写进去了**；写不进去就抛错，绝不留着垃圾值往下走。

        ★ 2026-10-12（日志 10:57:5x 实证）：旧写法在回读不符时只打印一行 ⚠，
          然后照旧去点「登录」—— 于是把 'TS2'、23 字符的叠加值这类垃圾账号
          提交给门户，门户回「账号不存在」。用户看到的就是「点登录没成功」，
          而日志里那行还写着 ✓。宁可在这一步明确失败（日志一眼看得懂、
          也不会污染门户侧的失败计数），也不要提交一个错的表单。
        """
        page = self._page()
        delay = int(cfg.get("type_delay_ms", 55))
        got = ""
        for round_ in (1, 2, 3):
            got = page.type_text(selector, want, label=label, delay_ms=delay, tries=2)
            if got == want:
                if mask:
                    self.emit("  ✓ 已输入「%s」：长度 %d，回读长度 %d"
                              % (label, len(want), len(got)))
                else:
                    self.emit("  ✓ 已输入「%s」：%r" % (label, got))
                return got
            self.emit("  ⚠ 「%s」回读不符（期望 %d 字符、实得 %d 字符），清空后再来一次"
                      % (label, len(want), len(got or "")))
            sleep_cancelable(0.4)
        raise RuntimeError("「%s」始终没能写进输入框（期望 %d 字符、实得 %d 字符）"
                           % (label, len(want), len(got or "")))

    def fill_and_submit(self):
        page = self._page()
        cfg = self.cfg
        # ★ v4.5：先等表单真的渲染出来（含"页面刚导航完、JS 还没把输入框画出来"那一档）
        self.wait_login_form_ready(float(cfg.get("form_ready_wait", 6)))
        info = page.info() or {}
        if urllib.parse.urlsplit(info.get("href", "")).hostname != cfg.get("portal_host"):
            raise RuntimeError("当前页面地址与配置的校园网门户不一致，已停止输入")
        self.emit("  页面：%s | %s" % (info.get("title", ""), info.get("href", "")))

        # 勾选可能存在的「同意/阅读」复选框（有才勾）
        try:
            checked = page.js(r"""
var boxes = __all('input[type=checkbox]');
var done = [];
for(var i=0;i<boxes.length;i++){
  var e = boxes[i];
  if(!__vis(e)) continue;
  var nm = (e.getAttribute('name') || '') + '';
  if(nm === 'C1' || nm === 'agree'){
    if(!e.checked){ e.click(); done.push(nm); }
  }
}
return done;
""", timeout=10)
            if checked:
                self.emit("  已勾选同意项：%s" % checked)
        except Exception:
            pass

        # 账号
        acc = cfg.get("account", "")
        got = self._type_checked(SEL_ACCOUNT, acc, "学号输入框", cfg)
        if not got:
            raise RuntimeError("学号输入框是空的（配置里的账号可能没读到）")

        # 密码
        pwd = self.password()
        if not pwd:
            raise RuntimeError("配置里的密码是空的 —— 先在界面里填一次并保存")
        self._type_checked(SEL_PASSWORD, pwd, "密码输入框", cfg, mask=True)

        # 运营商
        res = page.select_carrier(SEL_CARRIER, cfg.get("carrier", "@unicom"))
        if isinstance(res, dict) and res.get("ok"):
            self.emit("  ✓ 已选择运营商：%s（%s）" % (res.get("text"), res.get("value")))
        else:
            self.emit("  ⚠ 运营商选择未成功：%s；可选值=%s"
                      % ((res or {}).get("msg"), (res or {}).get("options")))
            if (res or {}).get("options"):
                self.emit("    提示：请把配置里的 carrier 改成上面列出的真实值之一")

        # ★★ 点「登录」之前的关键自检（2026-10-11 定案的真凶）：
        #   门户 a42.js 把登录表单的隐藏域从**页面 URL 的查询串**里取 ——
        #     otherParam += "<input type='hidden' name='wlanuserip' value='"+getQueryString('wlanuserip')+"'>"
        #     otherParam += "<input type='hidden' name='wlanacname' value='"+getQueryString('wlanacname')+"'>"
        #     otherParam += "<input type='hidden' name='mac'        value='"+getQueryString('mac')+"'>"
        #   若页面是光开 IP 首页来的，这几个域就是空的 → AC 收到一条没有会话绑定的登录请求
        #   → 门户回「您已经成功登录。」但数据通路不放通（假成功）。
        #   这里读一遍；空的当场按本机信息补上，保证登录请求一定带齐绑定参数。
        self._ensure_session_fields(info)

        # 真实点击登录按钮
        if self._boot_network_changed():
            raise RuntimeError("提交前检测到网络切换，停止本轮认证")
        page.click(SEL_LOGIN_BTN, "登录")
        return True

    def _ensure_session_fields(self, info=None):
        """保证登录表单里的 wlanuserip / wlanacname / mac 等隐藏域不为空。"""
        cfg = self.cfg
        host = cfg.get("portal_host", "10.2.5.251")
        ip = local_ipv4(host)
        params = parse_portal_query((info or {}).get("href"), host)
        want = {
            "wlanuserip": ip,
            "wlanacname": cfg.get("login_page_ac_name") or cfg.get("wlan_ac_name") or "",
            "wlanacip": cfg.get("login_page_ac_ip") or "",
            "mac": params.get("mac") or local_mac(ip),
            "loginMethod": str(cfg.get("login_method", 1)),
        }
        for key in ("wlanuserip", "wlanacname", "wlanacip", "mac"):
            if params.get(key):
                want[key] = params[key]
        want = dict((k, v) for k, v in want.items() if v)

        href = (info or {}).get("href") or ""
        self.emit("  页面 URL 里%s wlanuserip 参数：%s"
                  % ("带" if "wlanuserip=" in href else "【不带】", href[:110]))
        try:
            res = self._page().js(JS_FIX_LOGIN_HIDDEN % json.dumps(want), timeout=12)
        except Exception as e:
            self.emit("  ⚠ 会话参数自检失败（继续尝试登录）：%s" % e)
            return None
        if not isinstance(res, dict):
            self.emit("  ⚠ 会话参数自检返回异常，跳过（继续尝试登录）")
            return None
        if not res.get("ok"):
            self.emit("  · 会话参数自检跳过：%s" % res.get("msg", "未知原因"))
            return res
        before = res.get("before") or {}
        after = res.get("after") or {}
        self.emit("  登录表单 %s 的会话参数：原本 %s → 现在 %s"
                  % ("/".join(res.get("forms") or ["?"]), before, after))
        filled = res.get("filled") or []
        if filled:
            self.emit("  ★ 门户原本漏了这些（正是「提示成功、实际没网」的源头），已补齐：%s" % filled)
        else:
            self.emit("  ✓ 会话参数本来就齐：登录请求会带上 wlanuserip/wlanacname/mac 全套绑定信息")
        if res.get("absent"):
            self.emit("  · 表单里本来没有的域：%s" % res.get("absent"))
        return res

    # ---------- 注销（真点网页注销按钮 + 处理确认框） ----------
    # ---------- 真点注销按钮 + 处理确认框 ----------
    def click_logout_button(self):
        """点页面上的「注 销」按钮，并处理随后弹出的确认框。

        门户真实实现（a42.js）：
            function wc(){ Boxy.confirm(lang('确认注销?'), exit, {iserror:true}); }
        所以"点注销"是两步：点【注 销】→ 点确认框的【确定】。
        确认框可能是 DOM 弹窗（Boxy 就是画 DOM），也可能是原生 confirm —— 两种都处理。
        """
        page = self._page()
        page.click(SEL_LOGOUT_BTN, "注 销")
        sleep_cancelable(1.0)
        clicked = None
        blocked = None
        for _ in range(12):
            btn = page.find_confirm_button()
            if btn:
                if not btn.get("ok", True):
                    # 确认框还在动画里 / 被遮罩盖着 —— 先别急着点，等下一轮再看
                    self.emit("    · 确认框「%s」@ (%d, %d) 这会儿被 %s 盖着，等它稳定…"
                              % (btn.get("text"), btn.get("x"), btn.get("y"), btn.get("hit")))
                    blocked = btn
                    sleep_cancelable(0.5)
                    continue
                self.emit("  弹出确认框，鼠标点击「%s」@ (%d, %d) [%s]"
                          % (btn.get("text"), btn.get("x"), btn.get("y"), btn.get("cls") or btn.get("tag")))
                page.click_at(btn["x"], btn["y"])
                clicked = btn
                break
            sleep_cancelable(0.4)
        if not clicked and blocked:
            raise RuntimeError("注销确认按钮被遮挡，请在浏览器中手动确认")
        if not clicked:
            self.emit("  （页面上没有出现确认框，注销请求可能已经直接提交了）")
        return clicked

    def _wait_logged_out(self, seconds=18):
        """保留原页面，让确认后的异步请求和页面跳转完成，再复核门户。"""
        page = self._page()
        deadline = time.monotonic() + max(5, seconds)
        refresh_at = time.monotonic() + 5
        while True:
            check_cancel("等待注销完成")
            kind, info = self.sniff()
            on_portal = urllib.parse.urlsplit(info.get("href") or "").hostname == self.cfg["portal_host"]
            if on_portal and kind == "login" and info.get("hasAccount") and info.get("hasSubmit"):
                return kind, info
            if on_portal and "注销成功" in (info.get("title") or ""):
                return "login", info
            now = time.monotonic()
            if now >= deadline:
                return "other", info
            if now >= refresh_at:
                self.emit("注销页面尚未更新，重新核对门户状态")
                page.navigate(self.cfg["portal_home"], timeout=5)
                refresh_at = time.monotonic() + 4
            sleep_cancelable(0.25)

    def do_logout(self, quiet=False, tries=2):
        """通过自服务按本机 IP 注销，返回是否确认下线。
        """
        self.last_logout_note = ""
        check_cancel("注销")              # ★ v4.4：可随时「停止」
        self.prepare_network()
        # 前置检查：**只作为日志参考，绝不当闸门**。
        #   ★ 2026-10-11 (v3.5) 实机教训 —— 旧代码在这里 `if kind != "loggedin": return True`，
        #     等于把门户的判词当成结论。而门户的判词恰好是最不可信的那个：
        #     「假成功」留下的半在线会话，门户首页会给「页面已失效」，sniff() 返回 "expired"
        #     → 旧代码据此认定「本来就不在线」→ **自服务一步都没走** →
        #     本机那条在线记录原封不动，用户看到「注销完成」却照样能上网。
        #     这正是用户反馈的「每次都是没有注销」的一条真实来源。
        #   自服务「在线信息」表才是权威，所以**一律走到底**；门户说什么只打印出来供参考。
        portal_kind = None
        try:
            page = self._page()
            page.navigate(self.cfg.get("portal_home"), timeout=20)
            sleep_cancelable(1.0)
            portal_kind, info = self.sniff()
            self.last_state = (portal_kind, info)
            if portal_kind != "loggedin":
                self.emit("  门户侧显示【%s】（%s）—— 仅作参考，"
                          "自服务「在线信息」才是权威，继续走自服务。"
                          % (portal_kind, info.get("title") or portal_kind))
            else:
                self.emit("  门户侧显示【已在线】—— 继续走自服务强制下线。")
        except Exception as e:
            self.emit("  注销前的状态检查出错（继续走自服务）：%s" % e)

        ok = False
        try:
            ok = self.self_service_logout()
        except Exception as e:
            self.emit("  自服务注销过程出错：%s" % e)
            self.last_logout_note = "自服务注销出错"
            ok = False

        if not ok and portal_kind not in (None, "loggedin"):
            # 自服务这一路没能给出结论，但门户侧本来就显示不在线（login/expired 等）
            # → 按「本来就不在线」放行，避免 --relogin 在这种情形下被卡住。
            self.emit("  （自服务未能确认，但门户侧显示不在线 → 按【本来就不在线】处理）")
            self.last_logout_note = "自服务未确认；门户侧显示不在线（%s）" % portal_kind
            ok = True

        if ok and not quiet:
            self.emit("  （注销说明：%s）" % (self.last_logout_note or "已注销"))
        return bool(ok)

    def do_logout_portal(self):
        """只操作校园网门户，避免刷新中断注销请求。"""
        self.last_state = None
        self.last_logout_note = "门户注销未确认，请查看浏览器中的提示"
        page = self._page()
        page.cdp.call("Network.setCacheDisabled", {"cacheDisabled": True}, timeout=3)
        self.emit("打开校园网门户核对登录状态")
        page.navigate(self.cfg["portal_home"], timeout=8)
        deadline = time.monotonic() + 4
        while True:
            check_cancel("等待注销按钮")
            kind, info = self.sniff()
            on_portal = urllib.parse.urlsplit(info.get("href") or "").hostname == self.cfg["portal_host"]
            if on_portal and info.get("hasLogout"):
                break
            if on_portal and kind == "login" and info.get("hasAccount") and info.get("hasSubmit"):
                self.last_logout_note = "门户已显示登录表单，无需重复注销"
                return True
            if time.monotonic() >= deadline:
                self.last_logout_note = "未找到门户注销按钮，请检查当前登录状态"
                return False
            sleep_cancelable(0.2)
        self.click_logout_button()
        kind, info = self._wait_logged_out(float(self.cfg.get("logout_wait", 15)))
        self.last_state = (kind, info)
        if kind == "login":
            self.last_logout_note = "校园网门户已确认下线"
        self.emit(self.last_logout_note)
        return kind == "login"

    # ---------- 真实登录页（带会话参数） ----------
    def discover_login_query(self):
        """让 AC 把我们弹到它自己的登录页，并把它给的查询串原样抄下来。

        ★ 2026-10-11 定案：这是最忠实的取参数方式。
          AC 拦截外网请求时会把浏览器 302 到
              http://10.2.5.251/a79.htm?wlanuserip=…&wlanacname=…&url=…&mac=…
          这几个参数会被门户 JS 写进登录表单的隐藏域，缺了就没法真上网。
          自己拍脑袋拼 wlanacname 容易拍错（本机在不同接入端取值不一样：
          实测遇到过 BRAS 和 Main-RSR7716-X 两种），抄 AC 给的最保险。

        成功返回参数 dict，失败返回 {}。
        """
        if self.portal_query:
            return self.portal_query
        if not self.cfg.get("discover_login_page", True):
            return {}

        cfg = self.cfg
        host = cfg.get("portal_host", "10.2.5.251")

        # ★ v4.5：先用**窗口外的轻量探针**要一次 AC 跳转。
        #   它就是一次普通 HTTP 请求 —— AC 照样会 302 到自己的登录页，参数一模一样
        #   能抄到，但比"开一个浏览器逐站导航"快一个数量级；而且断网时不用干等
        #   浏览器的导航超时（原来第一个候选站就要等 9 秒）。
        #   轻量探针拿不到（AC 行为有差异等情况）时**原样退回**下面的浏览器导航。
        try:
            ev = {}
            cand0 = [u for u in (cfg.get("probe_url"), cfg.get("test_url")) if u]
            quick_online(cand0[:1], timeout=1.5, evidence=ev)
            if ev.get("intercepted"):
                q0 = parse_portal_query(ev.get("final") or "", host)
                if q0:
                    self.portal_query = q0
                    remember_portal_mac(q0.get("mac", ""))
                    self.emit("     ✓ 用轻量探针（不开浏览器）就抄到了 AC 的登录页参数：%s" % q0)
                    return q0
        except Exception as e:
            self.emit("     轻量探针没拿到参数（%s），改用浏览器探" % e)

        tout = min(4, int(cfg.get("discover_timeout", 9)))
        cands = [cfg.get("probe_url") or "", "http://www.baidu.com/",
                 "http://edge-http.microsoft.com/captiveportal/generate_204"]
        page = self._page()
        for u in cands:
            if not u:
                continue
            self.emit("   探一次外网，看 AC 会不会把我们弹到它自己的登录页：%s" % u)
            try:
                nav = page.navigate(u, timeout=tout)
            except Exception as e:
                self.emit("     打不开（%s），换一个再试" % e)
                continue
            href = (nav.get("href") or "")
            q = parse_portal_query(href, host)
            if q:
                self.portal_query = q
                remember_portal_mac(q.get("mac", ""))
                self.emit("     ✓ AC 自己给的登录页参数已抄下：%s" % q)
                return q
            if nav.get("ok") and not nav.get("err"):
                self.emit("     这次没被拦（直接打开了外网），换个地址再探")
        self.check_proxy()
        self.emit("     没探到 AC 的跳转参数，改用本机信息自己拼。")
        return {}

    def real_login_url(self, discover=True):
        """拼出「真实登录页」地址（形状与 AC 跳转时给的完全一致）。

        参数来源优先级：AC 自己给的 > 本机实测 > 配置。
        """
        cfg = self.cfg
        host = cfg.get("portal_host", "10.2.5.251")
        path = cfg.get("portal_login_path", "/a79.htm")
        q = dict(self.portal_query or {})
        if discover and not q:
            q = self.discover_login_query() or {}

        ip = q.get("wlanuserip") or local_ipv4(host) or ""
        acn = (q.get("wlanacname") or cfg.get("login_page_ac_name")
               or cfg.get("wlan_ac_name") or "")
        aci = q.get("wlanacip") or cfg.get("login_page_ac_ip") or ""
        mac = q.get("mac") or local_mac(ip) or ""
        url = q.get("url") or cfg.get("test_url") or DEFAULT_TEST_URL

        if mac:
            remember_portal_mac(mac)
        parts = []
        if ip:
            parts.append("wlanuserip=%s" % ip)
        if aci:
            parts.append("wlanacip=%s" % aci)
        if acn:
            parts.append("wlanacname=%s" % acn)
        parts.append("url=%s" % url)
        if mac:
            parts.append("mac=%s" % mac)
        return "http://%s%s?%s" % (host, path, "&".join(parts))

    def ensure_login_page(self, tries=4):
        """确保当前停在**真实**登录页（带 wlanuserip/wlanacname/mac 的那个）。

        ★ 绝不再打开光秃秃的 http://10.2.5.251/ —— 那是「注销页/首页」，
          在它上面登录只会得到一条没有会话绑定的假会话（门户说成功、实际上不了网）。
        返回 (kind, info)。
        """
        page = self._page()
        kind, info = self.last_state if self.last_state else ("other", {})
        # 已经在登录页上，还要再确认它是"带参数的那个"（URL 里有 wlanuserip）
        if kind == "login" and "wlanuserip=" in (info.get("href") or ""):
            return kind, info
        if kind == "login":
            self.emit("   当前登录页是不带参数的（%s）—— 重开成带会话参数的真实登录页"
                      % (info.get("href") or ""))
        url = ""
        for i in range(max(1, int(tries))):
            if not url:
                url = self.real_login_url()
                self.emit("   打开真实登录页（带 wlanuserip / wlanacname / mac 会话参数）：")
                self.emit("     %s" % url)
            try:
                page.navigate(url, timeout=15)
            except Exception as e:
                self.emit("   打开登录页失败（第 %d 次）：%s" % (i + 1, e))
                sleep_cancelable(0.8)
                continue
            # ★ v4.5：等"表单真的渲染出来"而不是死等固定 1.2 秒
            self.wait_login_form_ready(float(self.cfg.get("form_ready_wait", 6)))
            kind, info = self.sniff()
            self.last_state = (kind, info)
            if kind == "login":
                return kind, info
            # 没拿到登录框：可能是参数拼错了（AC 不认），把 AC 参数清掉重拼一次
            if i == 1 and self.portal_query:
                self.emit("   还是拿不到登录框，丢掉抄来的参数、改按本机信息重拼一次")
                self.portal_query = {}
                url = self.real_login_url(discover=False)
                self.emit("     %s" % url)
                try:
                    page.navigate(url, timeout=15)
                    self.wait_login_form_ready(float(self.cfg.get("form_ready_wait", 6)))
                    kind, info = self.sniff()
                    self.last_state = (kind, info)
                    if kind == "login":
                        return kind, info
                except Exception:
                    pass

        # 还是没拿到登录框 —— 最可能就是「门户按 cookie 给了注销页而非登录页」。
        # 清一次 cookie（本工具专用 profile，不碰你平时的 Edge）再试，逼它吐登录页。
        if kind != "login":
            self.emit("   仍拿不到登录框（识别为 %s），清一次本工具 profile 的 cookie 再试" % kind)
            try:
                page.clear_cookies()
            except Exception:
                pass
            try:
                page.navigate(url or self.real_login_url(discover=False), timeout=15)
                self.wait_login_form_ready(float(self.cfg.get("form_ready_wait", 6)))
                kind, info = self.sniff()
                self.last_state = (kind, info)
                if kind == "login":
                    self.emit("   ✓ 清 cookie 后拿到了登录页")
            except Exception as e:
                self.emit("   清 cookie 后再试失败：%s" % e)
        return kind, info

    # ---------- 自服务 ----------
    # ---------- 自服务（202.119.196.6:8080/Self）：登录 + 按本机 IP 强制下线 ----------
    #
    # ★ 2026-10-11：门户那个「注 销」按钮实测**点了没用**（点了、确认框也点了，
    #   紧接着探外网仍然"没被拦"）。改用自服务「在线信息」表里每条记录后面的
    #   「注销」—— 那是管理侧操作，才是真能断开的开关。
    #   自服务登录页：账号密码与校园网一致（同一学号同一密码），
    #   验证码区块默认 `class="form-group hide"`（首次登录不需要），
    #   表单里另有 `foo`/`bar` 两个 honeypot 字段必须保持为空。

    def self_service_url(self, sub=""):
        base = (self.cfg.get("self_service") or "http://202.119.196.6:8080/Self").rstrip("/")
        return base + (sub or "")

    def self_service_state(self):
        try:
            return self._page().js(JS_SELF_STATE, timeout=12) or {}
        except Exception:
            return {}

    def self_service_login(self, wait=15):
        """登录自服务。返回 (ok, note)。"""
        cfg = self.cfg
        page = self._page()
        st = self.self_service_state()
        if st.get("loggedIn"):
            self.emit("  自服务：已经是登录状态（浏览器里 cookie 还在），直接用")
            return True, "已登录"
        self.emit("  自服务：打开 %s" % self.self_service_url())
        page.navigate(self.self_service_url(), timeout=15)
        sleep_cancelable(1.2)
        st = self.self_service_state()
        if st.get("loggedIn"):
            self.emit("  自服务：打开后已经是登录状态")
            return True, "已登录"
        if not st.get("hasLoginForm"):
            return False, "没找到自服务登录表单（当前 %s）" % ((st.get("href") or "")[:80])
        if st.get("needCaptcha"):
            self.emit("  ⚠ 自服务要图形验证码（历史失败次数 %r）—— 需要人工，脚本代替不了。"
                      % (st.get("captchaTries") or ""))
            return False, "需要验证码"
        acct = cfg.get("self_service_account") or cfg.get("account") or ""
        # 自服务密码：默认与校园网同一套（实测同一个学号同一个密码）；
        # 若单独配了 self_service_password_b64 就用它的。
        sb = cfg.get("self_service_password_b64") or ""
        if sb:
            try:
                pwd = base64.b64decode(sb + "=" * (-len(sb) % 4)).decode("utf-8")
            except Exception:
                pwd = ""
        else:
            pwd = self.password()
        if not acct or not pwd:
            return False, "还没配置账号/密码"
        self.emit("  自服务：逐字输入账号密码（honeypot 字段 foo/bar 保持为空）")
        got_a = page.type_text(SELF_SEL_ACCOUNT, acct, "自服务·账号框")
        got_p = page.type_text(SELF_SEL_PASSWORD, pwd, "自服务·密码框")
        if got_a != acct or len(got_p or "") != len(pwd):
            return False, ("账号/密码没写进去（账号 %d/%d 字符，密码 %d/%d 字符）"
                           % (len(got_a or ""), len(acct), len(got_p or ""), len(pwd)))
        guard = page.js(r"""
        var foo = document.querySelector('input[name=foo]');
        var ce  = document.querySelector('input#code');
        var cv = false;
        if(ce){ var r = ce.getBoundingClientRect(); cv = (r.width > 1 && r.height > 1); }
        return {foo: foo ? String(foo.value||'') : '', captcha: cv};
        """, timeout=10) or {}
        if guard.get("captcha"):
            return False, "提交前发现要验证码"
        if guard.get("foo"):
            self.emit("    · honeypot 字段莫名有值，清空它")
            page.js("var e=document.querySelector('input[name=foo]'); if(e){e.value='';} return true;",
                    timeout=8)
        page.click(SELF_SEL_SUBMIT, "自服务·登 录")
        end = time.time() + max(5.0, float(wait))
        while time.time() < end:
            sleep_cancelable(0.6)
            st = self.self_service_state()
            if st.get("loggedIn"):
                self.emit("  自服务：登录成功 → %s" % ((st.get("href") or "")[:90]))
                return True, "已登录"
        st = self.self_service_state()
        if st.get("needCaptcha"):
            self.emit("  ⚠ 自服务要求图形验证码 —— 需要人工")
            return False, "需要验证码"
        return False, "登录后没看到「在线信息」页（当前 %s）" % ((st.get("href") or "")[:80])

    def self_service_logout(self, wait_after=5.0):
        """登录自服务 → 在「在线信息」里按 **本机 IP** 找到记录 → 真实点击该行「注销」。

        返回 True = 已提交注销、且复验查不到本机在线记录（或"自服务不可达 + 门户已回登录页"双向印证）。
        """
        cfg = self.cfg
        page = self._page()
        self.last_logout_note = ""
        check_cancel("自服务注销")        # ★ v4.4：可随时「停止」
        myip = local_ipv4(cfg.get("portal_host", "10.2.5.251"))
        self.emit("自服务强制下线：本机 IP = %s" % myip)
        ok, note = self.self_service_login()
        if not ok:
            self.last_logout_note = note
            return False
        st = self.self_service_state()
        if "/dashboard" not in ((st.get("href") or "")):
            page.navigate(self.self_service_url("/dashboard"), timeout=15)
            sleep_cancelable(1.4)
            st = self.self_service_state()
        if not st.get("loggedIn"):
            self.last_logout_note = "自服务里没看到「在线信息」页"
            return False

        mark = page.js(JS_SELF_MARK_LOGOUT % json.dumps(myip), timeout=15) or {}
        rows = int(mark.get("rows") or 0)
        if rows == 0:
            self.emit("  自服务「在线信息」里没有 IP = %s 的记录" % myip)
            ips = mark.get("allIps") or []
            if ips:
                self.emit("    （表里现有的 IP：%s）" % ", ".join(ips))
            else:
                self.emit("    （表是空的 —— 本机本来就不在线）")
            self.last_logout_note = "自服务无本机在线记录"
            return True
        self.emit("  「在线信息」命中 %d 条本机记录：" % rows)
        for one in (mark.get("info") or []):
            self.emit("    · %s" % one)
        if int(mark.get("marked") or 0) == 0:
            self.emit("  ⚠ 命中了行，但行里没找到「注销」按钮")
            self.last_logout_note = "自服务里没找到注销按钮"
            return False
        self.emit("  鼠标点击该行的「注销」（真实点击）")
        page.click('[data-wb-logout="1"]', "在线记录·注销")
        clicked = None
        for _ in range(12):
            sleep_cancelable(0.4)
            btn = page.find_confirm_button()
            if not btn or not btn.get("ok", True):
                continue
            self.emit("  弹出确认框，鼠标点击「%s」@ (%d, %d)"
                      % (btn.get("text"), btn.get("x"), btn.get("y")))
            page.click_at(btn["x"], btn["y"])
            clicked = btn
            break
        if not clicked:
            self.emit("  （没出现确认框，注销请求应该已经直接提交）")
        self.emit("  等 %.0f 秒让服务器处理…" % wait_after)
        sleep_cancelable(max(2.0, float(wait_after)))

        # ---------- 复验：重开自服务，看本机记录还在不在 ----------
        try:
            page.navigate(self.self_service_url("/dashboard"), timeout=20)
            sleep_cancelable(1.2)
            st2 = self.self_service_state()
            if st2.get("loggedIn"):
                mark2 = page.js(JS_SELF_MARK_LOGOUT % json.dumps(myip), timeout=15) or {}
                left = int(mark2.get("rows") or 0)
                if left == 0:
                    self.emit("  ✓ 自服务「在线信息」里已查不到本机记录 —— 注销生效")
                    self.last_logout_note = "自服务注销成功"
                    return True
                self.emit("  ⚠ 自服务里本机记录仍有 %d 条（可能没生效）" % left)
                self.last_logout_note = "自服务注销未生效"
                return False
            # 自服务进不去了 —— 不直接下结论（旧版这里一律算成功，属于乐观假设），
            # 用门户交叉印证一次：注销成功后门户首页应该回到【上网登录页】(login)。
            # ★ v3.5：只有"双向印证"才判成功；门户说别的就如实报"无法确认"。
            return self._confirm_disconnected("自服务页面已不可达")
        except Exception as e:
            self.emit("  复验时自服务不可达（%s）" % e)
            return self._confirm_disconnected("自服务不可达：%s" % e)

    def _confirm_disconnected(self, why):
        """自服务够不到时，用门户页面交叉印证「是否真的断开了」。

        注销成功后门户首页应当回到【上网登录页】(sniff → "login")。
        返回 True 仅当门户给出该印证；否则如实返回 False（不猜）。
        """
        try:
            page = self._page()
            page.navigate(self.cfg.get("portal_home"), timeout=15)
            sleep_cancelable(1.0)
            k2, i2 = self.sniff()
            self.last_state = (k2, i2)
            if k2 == "login":
                self.emit("  ✓ 门户已回到【上网登录页】—— 与「已断开」双向印证（%s）" % why)
                self.last_logout_note = "自服务注销成功（%s + 门户已回登录页）" % why
                return True
            self.emit("  ⚠ %s，但门户显示【%s】—— 无法确认是否断开，按【未确认】处理"
                      % (why, k2))
            self.last_logout_note = "无法确认（%s；门户显示 %s）" % (why, k2)
            return False
        except Exception as e:
            self.emit("  自服务与门户都不可达（%s）—— 网络确已中断，按「已断开」处理" % e)
            self.last_logout_note = "自服务注销成功（%s；门户也不可达）" % why
            return True

    def open_self_service(self):
        """打开自服务并**尽量自动登录**，停在「在线信息」页，供人工处置。"""
        url = self.cfg.get("self_service", "http://202.119.196.6:8080/Self")
        page = self._page()
        check_cancel("打开自服务")        # ★ v4.4：可随时「停止」
        self.emit("打开自服务界面：%s" % url)
        ok, note = False, ""
        try:
            ok, note = self.self_service_login()
        except Exception as e:
            self.emit("  自动登录自服务出错：%s" % e)
        if ok:
            page.navigate(self.self_service_url("/dashboard"), timeout=15)
            sleep_cancelable(1.0)
            self.emit("  已登录并停在「在线信息」页 —— 可直接看本机（IP %s）那条记录。"
                      % local_ipv4(self.cfg.get("portal_host", "10.2.5.251")))
        else:
            page.navigate(url, timeout=15)
            sleep_cancelable(0.8)
            pr = page.probe() or {}
            self.emit("  已打开（标题：%s）" % (pr.get("title", "")[:60]))
            self.emit("  ⚠ 自动登录没成（%s）—— 请手动登录后进「在线信息」处置。" % (note or "未知原因"))
        return True

    # ---------- 状态 ----------
    def check(self):
        """只读检查当前状态，返回结论字典（给界面/命令行判词用）。

        ★ v4.0 改：原来只返回门户识别的 kind，界面上也只能含糊写「详见日志」。
          用户要求「检查状态如果连接不到其它网站要显示无连接」，所以这里
          把**外网实测**提到与门户判词同级，并给出 verdict：

            verdict == "ok"      外网真的打得开            → 界面显示【✅ 已连接】
            verdict == "noconn"  外网一个网站都打不开      → 界面显示【❌ 无连接】
                                 （哪怕门户嘴上说"已在线" —— 那正是"假在线"）
        """
        cfg = self.cfg
        page = self._page()
        check_cancel("检查状态")          # ★ v4.4：可随时「停止」
        page.navigate(cfg.get("portal_home"), timeout=15)
        sleep_cancelable(1.5)
        kind, info = self.sniff()
        self.emit("门户首页 → 识别为：%s（标题：%s）" % (kind, info.get("title", "")))
        if kind == "login":
            self.emit("  = 门户判定本机【未认证】，页面上有登录框（学号/密码/登录按钮）")
        elif kind == "loggedin":
            self.emit("  = 门户判定本机【已在线】，页面上有「注 销」按钮，标题 %r"
                      % info.get("title", ""))
        elif kind == "fail":
            self.emit("  = 门户显示【信息页】（认证被拒）：%s" % info.get("body", "")[:80])

        # ---- 真实的连通性：不看门户怎么说，直接去开别的网站 ----
        self.emit("外网连通性检查（真实打开其它网站，而不是只信门户的判词）：")
        ok, sec, det = False, None, "未测试"
        try:
            ok, sec, det = self.verify()
        except Exception as e:
            det = "外网复核出错：%s" % e
        if ok:
            self.emit("  ✓ 外网可访问：%s" % det)
        else:
            self.emit("  ✗ 无连接 —— 一个网站都打不开：%s" % det)

        # ---- 结论 ----
        if ok:
            verdict = "ok"
            self.emit("结论：✅ 已连接（外网实测可访问%s）"
                      % (("，%.2f 秒" % sec) if sec else ""))
        else:
            verdict = "noconn"
            if kind == "loggedin":
                self.emit("结论：❌ 无连接 —— 门户显示【已在线】，但外网打不开，"
                          "这是一条对本机无效的会话（假在线）")
            else:
                self.emit("结论：❌ 无连接 —— 门户显示【%s】，且外网打不开" % kind)

        # 顺便把「真正该打开的登录页地址」打出来（只算不发请求，纯只读）
        try:
            self.emit("真实登录页地址（登录时用的就是它）：%s"
                      % self.real_login_url(discover=False))
        except Exception as e:
            self.emit("（拼真实登录页地址失败：%s）" % e)
        return {"portal": kind, "online": bool(ok), "sec": sec,
                "detail": det, "verdict": verdict}

    # ---------- 门户页状态（读门户自己渲染出的页面，不是爬后台接口） ----------
    def portal_state(self):
        page = self._page()
        page.navigate(self.cfg.get("portal_home"), timeout=15)
        sleep_cancelable(1.3)
        kind, info = self.sniff()
        return kind, info

    def resolve_state(self, test_url):
        """判定当前到底该怎么走。返回 dict(state=..., sec=..., detail=...)。

        state ∈ {online, need_login, stale, unknown}

        ★ 为什么要绕这一圈：
          注销之后 AC 有「宽限期」—— 会话已经清掉（门户显示登录页），
          但数据通路还会通一小段时间。于是"外网能打开"这一刻并不可靠。
          旧版 exe 就是只认一个信号，才会出现「提示成功却没网」。
          所以这里必须看两个信号：门户页自己怎么说 + 外网能不能开。
        """
        page = self._page()
        self.emit("① 打开外网站点：%s（被拦截时登录页会自动跳出）" % test_url)
        nav = page.navigate(test_url, timeout=min(5, int(self.cfg.get("nav_timeout", 45))))
        self.emit("   加载：%s  用时 %.2f 秒  最终地址 %s"
                  % ("完成" if nav.get("ok") else "失败/超时", nav.get("sec", 0.0),
                     (nav.get("href") or "")[:80]))

        self.emit("② 等待登录页跳出（最多 %ss）…" % self.cfg.get("wait_login_page", 22))
        kind, info = self.wait_for_login_page(int(self.cfg.get("wait_login_page", 22)))
        self.emit("   当前页面：%s（%s）" % (kind, info.get("title", "")))

        if kind == "login":
            # ★ 免费收获：这次导航本来就是"开外网等 AC 弹登录页"，
            #   弹出来的地址里带着 AC 认证过的 wlanuserip/wlanacname/mac —— 直接抄下来，
            #   后面 ensure_login_page() 就能用**一模一样**的地址重开，不用猜参数。
            q = parse_portal_query(info.get("href") or "", self.cfg.get("portal_host", ""))
            if q:
                self.portal_query = q
                remember_portal_mac(q.get("mac", ""))
                self.emit("   ✓ 顺手记下 AC 给的登录页参数：%s" % q)
            self.last_state = (kind, info)
            return {"state": "need_login", "sec": None, "detail": "网站被拦截、登录页已跳出"}
        if kind == "fail":
            return {"state": "need_login", "sec": None, "detail": "门户显示信息页"}

        # 没被拦截 → 用门户页确认真实状态（不能用"外网通"单独下结论）
        self.emit("   没被拦截。打开门户首页核对真实状态…")
        if not nav.get("ok") or info.get("errPage") or (nav.get("href") or "").startswith("chrome-error:"):
            self.check_proxy(str(nav.get("err")) + str(info.get("body", "")))
        pkind, pinfo = self.portal_state()
        if pkind != "loggedin":
            self.check_proxy()
        self.emit("   门户首页显示：%s（标题 %r）" % (pkind, pinfo.get("title", "")))

        if pkind == "login":
            return {"state": "need_login", "sec": None,
                    "detail": "门户显示未认证（刚才外网能开可能只是注销宽限期）"}

        if pkind == "loggedin":
            ok, sec, det = self.verify(test_url)
            if ok:
                return {"state": "online", "sec": sec, "detail": "门户显示已在线，且外网实测可访问"}
            return {"state": "stale", "sec": None,
                    "detail": "门户说已在线，但外网打不开 —— 这是一条对本机无效的会话"}

        # 门户页也判不出来 → 退回外网探针
        ok, sec, det = self.verify(test_url)
        if ok:
            return {"state": "online", "sec": sec, "detail": "门户页状态未知，但外网实测可访问"}
        return {"state": "need_login", "sec": None, "detail": "拿不到有效状态，按未认证处理"}

    # ---------- 极速登录（已知被拦截、参数在手时专用） ----------
    def fast_login(self):
        """已知「外网被 AC 拦截、且已拿到 AC 登录页参数」时的最短登录路径。

        ★ v4.5（用户要求「把这个冗余的过程删掉」）。

        背景 —— 旧的开机流程在**已经确凿知道被拦截**的前提下，还要用浏览器
        把同样的事情再问三遍（实测日志 10:59:46→11:00:21，共 35 秒）：

          · resolve_state() 打开百度，等 15.48 秒超时  → 才知道"没打开"；
          · wait_for_login_page() 再等 6 秒           → 才知道"没被拦"；
          · discover_login_query() 用浏览器探两次外网 → 才拿到 AC 参数。

        而这三件事，**窗口外的那次轻量探针早就答完了**：它发出外网请求、
        被 AC 302 到门户，那个跳转地址就是 AC 自己给的登录页地址，里面
        wlanuserip / wlanacname / mac 一应俱全。所以这里直接：

            开真实登录页 → 填账号密码 → 点登录 → 等门户结果 → 外网复核

        返回：
          · None                        → 捷径不适用/没走通，请调用方回退到 connect()
          · {"ok":bool,"sec":…,"detail":…,"hard":bool}
                hard=True 表示门户**明确拒绝**了认证（账号/密码/运营商的问题），
                这种情况再走一遍完整流程也是同样结果，不必重试。
        """
        cfg = self.cfg
        test_url = cfg.get("test_url", DEFAULT_TEST_URL)

        # 别让上一次的页面识别结果把 ensure_login_page 短路掉
        self.last_state = None
        self.emit("   直接打开真实登录页（参数来自刚才那次轻量探针，跳过浏览器探测）…")
        kind, info = self.ensure_login_page(tries=2)
        if kind != "login":
            self.emit("   ⚠ 没能拿到登录框（当前识别为 %s：%s）" % (kind, info.get("title") or ""))
            return None

        try:
            self.fill_and_submit()
        except Exception as e:
            self.emit("   填表/点击出错：%s" % e)
            return None

        rkind, rinfo = self.wait_portal_result(int(cfg.get("wait_portal_result", 15)))
        if rkind == "fail":
            det = "门户拒绝认证：%s" % ((rinfo.get("body") or "信息页")[:80])
            self.emit("   %s" % det)
            return {"ok": False, "sec": None, "detail": det, "hard": True}
        self.emit("   门户显示：%s —— %s"
                  % (rinfo.get("title", "结果页"), (rinfo.get("tips") or "")[:40]))

        ok, sec, det = self.verify(test_url)
        if ok:
            return {"ok": True, "sec": sec, "detail": "登录成功，已连接（%.2f 秒）" % sec,
                    "hard": False}
        return {"ok": False, "sec": sec, "detail": "登录后仍无连接：%s" % det, "hard": False}

    # ---------- 纯净登录（「登录」按钮专用） ----------
    def simple_connect(self, force=False):
        form_retry = False
        timeouts = 0
        while True:
            check_cancel("开始认证")
            if self._boot_network_changed():
                return False, None, "无线网络已变化，停止本轮认证"
            try:
                ok, sec, detail = self._login_once()
            except AuthenticationTimeout:
                if self._boot_network_changed():
                    return False, None, "主接口已变化，停止重试"
                if self.cfg.get("_boot_browser") and quick_online([EDGE_PROBE], timeout=1)[0]:
                    return True, 0, "认证超时后已验证外网，停止重复提交"
                if timeouts == 3:
                    return False, None, "校园网认证连续超时，已重试 3 次，请稍后再登录。"
                timeouts += 1
                self.emit("校园网认证超时，2 秒后重试（%d/3）" % timeouts)
                sleep_cancelable(2)
                continue
            except LoginFormUnavailable as exc:
                if not form_retry:
                    form_retry = True
                    self.emit("未找到登录表单，立即重新探测，尚未提交账号")
                    continue
                ok, sec, detail = False, None, str(exc)
            if not ok and self.proxy_warning and not detail.startswith("门户拒绝认证"):
                detail += "\n" + self.proxy_warning
            return ok, sec, detail

    def _read_wifi(self, target, guid=None):
        radio = getattr(self, "_radio", None)
        if radio:
            return radio.read(target, guid)
        item = boot_interface(target, guid)
        if not item:
            raise OSError("备用查询未确认接口")
        return item

    def _confirmed_wifi(self, target, guid, was_connected=False):
        # None 仅表示成功枚举后确认接口消失；查询故障始终是未知。
        missing = 0
        lost = 0
        for wait in (0, 0.5, 1):
            if wait:
                sleep_cancelable(wait)
            try:
                item = self._read_wifi(target, guid)
            except (RuntimeError, OSError) as exc:
                self.emit("无线查询未知，保留已有结果：%s" % exc)
                continue
            if item is None:
                missing += 1
            elif was_connected and not item[2] and not item[3]:
                lost += 1
            else:
                return item
        if missing == 3:
            return None
        if lost == 3:
            return item
        raise OSError("主接口状态尚未确认")

    def _boot_network_changed(self):
        if not self.cfg.get("_boot_browser") or not self.cfg.get("wireless"):
            return False
        if getattr(self, "_boot_stopped", False):
            return True
        target = self.cfg.get("wifi_ssid") or "CUMT_Stu"
        try:
            item = self._confirmed_wifi(target, self.cfg.get("_boot_guid"), True)
        except OSError:
            item = None
        if not item or item[2] != target or item[3]:
            self._deferred = True
            return True
        return getattr(self, "_boot_stopped", False)

    def _login_once(self):
        """开机与手动登录使用同一条浏览器路径，复用已跳转的表单。"""
        cfg = self.cfg
        test_url = cfg.get("test_url") or DEFAULT_TEST_URL
        host = cfg["portal_host"]
        self.last_state = None
        self.portal_query = {}
        self.proxy_warning = ""
        self.emit(APP_VERSION + " 浏览器认证开始")
        if not cfg.get("_boot_browser"):
            self.prepare_network()
        probe = cfg.get("probe_url") or "http://connect.rom.miui.com/generate_204"
        boot = cfg.get("_boot_browser")
        found = queue.Queue()
        custom = probe != "http://connect.rom.miui.com/generate_204"
        online = threading.Event()
        if boot:
            for endpoint in ([probe] if custom else [EDGE_PROBE, probe]):
                threading.Thread(target=discover_session, args=(endpoint, host, found, online),
                                 daemon=True).start()
        page = self._page()
        page.cdp.call("Network.setCacheDisabled", {"cacheDisabled": True}, timeout=3)
        direct = ""
        if boot:
            try:
                direct = found.get(timeout=0.15)
            except queue.Empty:
                pass
        if online.is_set() and not direct and not self._boot_network_changed():
            return True, 0, "启动期间已验证外网，跳过登录"
        fallback = EDGE_PROBE if boot and not custom else probe
        for url in ([direct, fallback] if direct else [fallback]):
            if url == direct and not valid_session(url, host):
                continue
            self.emit("① 直达本次校园网会话登录页" if url == direct else "① 浏览器打开检测页，等待校园网跳转")
            nav = page.navigate(url, timeout=2 if boot else 3)
            kind, info = self.wait_for_login_page(2, grace=0.6) if nav.get("ok") else ("other", {})
            href = info.get("href") or nav.get("href") or ""
            self.emit("检测页耗时 %.2f 秒，页面类型 %s" % (nav.get("sec", 0), kind))
            if boot and kind == "fail" and urllib.parse.urlsplit(href).hostname == host:
                self.emit("检测页返回门户信息页，跳过重复探测，改查门户首页")
                break
            if url != direct or (kind == "login" and valid_session(href, host)):
                break
        if urllib.parse.urlsplit(href).hostname != host or kind != "login":
            probe_error = str(nav.get("err")) + str(info.get("body"))
            self.emit("未跳转，直接检查门户当前状态")
            page.navigate(cfg["portal_home"], timeout=5)
            kind, info = self.wait_for_login_page(3)
            href = info.get("href") or ""
            if urllib.parse.urlsplit(href).hostname != host:
                kind = "other"
            if kind == "loggedin":
                ok, sec, detail = self.verify(test_url)
                if ok:
                    return True, sec, "门户在线，外网验证通过"
                self.check_proxy(probe_error)
                return False, sec, "门户在线但外网验证失败，请检查代理或使用注销后重登。%s" % detail
            self.check_proxy(probe_error)
        if kind != "login":
            raise LoginFormUnavailable("未识别到校园网登录页，请确认 Wi-Fi 和代理设置")
        self.portal_query = parse_portal_query(href, host)
        if self.portal_query:
            remember_portal_mac(self.portal_query.get("mac", ""))
        else:
            self.emit("门户首页缺少会话参数，尝试备用检测地址")
            nav = page.navigate(probe if fallback == EDGE_PROBE else EDGE_PROBE, timeout=4)
            self.portal_query = parse_portal_query(nav.get("href"), host)
            if not self.portal_query:
                self.check_proxy(str(nav.get("err")))
                page.navigate(self.real_login_url(discover=False), timeout=5)
            kind, info = self.wait_for_login_page(3)
            if kind != "login":
                raise LoginFormUnavailable("未找到可用的登录表单")

        if not (info.get("hasAccount") and info.get("hasSubmit")):
            if not self.wait_login_form_ready(timeout=2):
                raise LoginFormUnavailable("登录表单尚未准备好")
        # ② 输入账号密码 + 选运营商 + 点「登录」
        check_cancel("输入账号密码")
        if self._boot_network_changed():
            return False, None, "无线网络已变化，停止本轮认证"
        if online.is_set() and not direct and not self._boot_network_changed():
            return True, 0, "提交前已验证联网，跳过登录"
        self.emit("② 输入账号密码并点击「登录」…")
        try:
            self.fill_and_submit()
        except Exception as e:
            self.emit("   输入/点击出错：%s" % e)
            return False, None, "输入或点击登录出错：%s" % e

        # ③ 等门户返回结果页（唯一的作用是提前发现「认证被拒」）
        check_cancel("等门户结果")
        self.emit("③ 等待门户返回结果（最多 %ss）…"
                  % cfg.get("wait_portal_result", 30))
        rkind, rinfo = self.wait_portal_result(int(cfg.get("wait_portal_result", 30)))
        if rkind == "fail":
            reason = (rinfo.get("body") or "").strip()
            reason = re.split(r"一体化网络|温馨提示|其他故障报修", reason, maxsplit=1)[0].strip()[:100]
            self.emit("门户认证结果：%s" % reason)
            if re.search(r"(?:密码|口令|账号|帐号|用户名|用户|学号).{0,16}(?:错误|有误|不正确|不存在|无效|不匹配)", reason):
                return False, None, "门户拒绝认证：请检查账号、密码及运营商。%s" % reason
            if re.search(r"(?:radius\s*)?认证\s*超时|radius\s*(?:超时|timeout)", reason, re.I):
                raise AuthenticationTimeout()
            return False, None, "门户拒绝认证：%s" % (reason or "请查看登录页提示")
        self.emit("   门户显示：%s —— %s"
                  % (rinfo.get("title", "结果页"), (rinfo.get("tips") or "")[:40]))

        if rkind != "loggedin":
            if rkind in ("other", "login"):
                raise AuthenticationTimeout()
            return False, None, "未收到门户登录成功确认"
        # ④ 真实外网复核 —— 登录后到底有没有连接，以此为准
        check_cancel("验证外网")
        self.emit("④ 验证登录后能否打开其它网站…")
        ok, sec, det = self.verify(test_url)
        if ok:
            self.emit("★ 结果：登录成功，已连接（打开 %s 耗时 %.2f 秒）" % (test_url, sec))
            return True, sec, "登录成功，已连接（%.2f 秒）" % sec
        self.check_proxy(det)
        self.emit("★ 结果：登录未成功，连接不通 —— %s" % det)
        return False, sec, "登录后仍无连接：%s" % det

    # ---------- 主流程 ----------
    def connect(self, force=False):
        cfg = self.cfg
        max_attempts = max(1, int(cfg.get("max_attempts", 2)))
        test_url = cfg.get("test_url", DEFAULT_TEST_URL)

        self.emit("=" * 58)
        self.emit("开始：真浏览器登录（账号 %s）" % self.full_account())
        self.prepare_network()

        for attempt in range(1, max_attempts + 1):
            check_cancel("登录尝试")      # ★ v4.4：可随时「停止」
            self.emit("-" * 58)
            self.emit("第 %d/%d 次尝试" % (attempt, max_attempts))

            st = self.resolve_state(test_url)
            self.emit("   状态判定：%s（%s）" % (st["state"], st["detail"]))

            if st["state"] == "online":
                self.emit("★ 结果：成功（打开 %s 耗时 %.2f 秒）" % (test_url, st["sec"] or 0.0))
                return True, st["sec"], st["detail"]

            if st["state"] == "stale":
                self.emit("   按需求处置：去自服务把本机那条无效会话踢下线，再登录。")
                try:
                    self.do_logout()
                except Exception as e:
                    self.emit("  注销过程出错：%s" % e)
                sleep_cancelable(1.5)
                st2 = self.resolve_state(test_url)
                self.emit("   注销后重判：%s（%s）" % (st2["state"], st2["detail"]))
                if st2["state"] == "online":
                    self.emit("★ 结果：成功（打开 %s 耗时 %.2f 秒）" % (test_url, st2["sec"] or 0.0))
                    return True, st2["sec"], st2["detail"]

            # 走到这里 = 需要登录：确保当前停在**带会话参数的真实登录页**
            self.emit("   打开真实登录页（带 wlanuserip/wlanacname/mac 的那个）…")
            kind, info = self.ensure_login_page(tries=3)
            if kind != "login":
                self.emit("   ⚠ 拿不到登录页（当前 %s）—— 门户可能不在线或页面结构变了。" % kind)
                self.emit("     为不误报成功，本轮按失败处理。")
                break

            self.emit("③ 在真实页面上输入账号密码并点击「登录」…")
            self.fill_and_submit()

            self.emit("④ 等待门户返回结果页（最多 %ss）…" % cfg.get("wait_portal_result", 30))
            rkind, rinfo = self.wait_portal_result(int(cfg.get("wait_portal_result", 30)))
            if rkind == "fail":
                self.emit("   门户显示：信息页（认证被拒）→ %s" % rinfo.get("body", "")[:90])
                self.emit("★ 本轮失败：门户明确拒绝了这次认证。")
                if attempt < max_attempts:
                    self.emit("⑥ 去自服务把本机踢下线，再重来一次。")
                    try:
                        self.do_logout(quiet=False)
                    except Exception as e:
                        self.emit("  注销过程出错：%s" % e)
                    sleep_cancelable(1.0)
                continue
            self.emit("   门户显示：%s —— %s"
                      % (rinfo.get("title", "结果页"), (rinfo.get("tips") or "")[:40]))

            self.emit("⑤ 真实外网复核（唯一成功判据：网页真的打得开）…")
            ok, sec, det = self.verify(test_url)
            if ok:
                self.emit("★ 结果：成功（打开 %s 耗时 %.2f 秒）" % (test_url, sec))
                return True, sec, det
            self.emit("★ 本轮失败：%s" % det)
            if attempt < max_attempts:
                self.emit("⑥ 去自服务把本机踢下线，再重来一次。")
                try:
                    self.do_logout(quiet=False)
                except Exception as e:
                    self.emit("  注销过程出错：%s" % e)
                sleep_cancelable(1.0)

        self.emit("-" * 58)
        self.emit("两次都未成功 → 自动跳转自服务界面。")
        try:
            self.open_self_service()
        except Exception as e:
            self.emit("打开自服务失败：%s" % e)
        return False, None, "两次登录均未成功，已跳转自服务"

    # ---------- 注销 → 立刻重登（原子流程，全程不离开门户内网） ----------
    def relogin(self):
        """按人工的两步走：① 走自服务把本机踢下线 ② 回登录页填账号密码点「登录」。

        ★ 这条流程刻意【不先打开外网站点】。
          旧写法注销后先去开 baidu 等拦截，可注销的瞬间外网正断着，
          那一步会干等几十秒（实测就是这么卡住的）。

        ★ 2026-10-11 更正：登录页**必须**是带会话参数的那个
          （http://10.2.5.251/a79.htm?wlanuserip=…&wlanacname=…&mac=…）。
          以前开的 http://10.2.5.251/ 是「注销页/首页」，在它上面填表点登录，
          门户会回「您已经成功登录。」，但那个会话没有绑定到本机端口 ——
          于是「提示成功、实际没网」。现在统一走 real_login_url()。

        结果：成功 → (True, 耗时秒, 说明)；失败 → (False, None, 说明) 并已跳自服务。
        """
        cfg = self.cfg
        test_url = cfg.get("test_url", DEFAULT_TEST_URL)
        max_attempts = max(1, int(cfg.get("max_attempts", 2)))
        recheck = float(cfg.get("recheck_delay", 3.0))
        check_cancel("注销后重登")        # ★ v4.4：可随时「停止」
        self.prepare_network()

        self.emit("=" * 58)
        self.emit("开始：注销 → 重新登录（真点网页按钮，账号 %s）" % self.full_account())
        self.emit("目标站点：%s" % test_url)
        # 这一步会把网先掐掉。留个痕迹，万一被中断，下次启动能立刻发现。
        mark_pending(True, "注销重登进行中")

        fatal = ""
        for attempt in range(1, max_attempts + 1):
            self.emit("-" * 58)
            self.emit("第 %d/%d 轮" % (attempt, max_attempts))

            # ① 注销：走自服务，把「在线信息」里 IP = 本机 的那条踢下线
            self.emit("① 注销：打开自服务 → 登录 → 在「在线信息」里注销本机 IP 那条记录")
            logout_note = ""
            try:
                self.do_logout(quiet=False, tries=1)
                logout_note = getattr(self, "last_logout_note", "")
            except Exception as e:
                self.emit("  注销过程出错（继续尝试登录）：%s" % e)

            # ② 打开**真实**登录页（带 wlanuserip/wlanacname/mac 的那个内网地址）
            self.emit("② 打开真实登录页（带会话参数，内网地址无需外网）")
            kind, info = self.ensure_login_page(tries=4)
            self.emit("   当前页面：%s（标题 %r）" % (kind, info.get("title", "")))
            self.emit("   页面地址：%s" % (info.get("href") or "")[:120])
            if logout_note == "会话已失效" or kind == "expired":
                # ★ 服务器侧已经没有这条会话 —— 注销和登录都无从谈起，重试纯属浪费时间
                self.emit("   ⚠ 门户会话已失效（%s）—— 无法用「注销→重登」恢复。"
                          % (info.get("title") or logout_note))
                fatal = "会话已失效"
                break
            if kind != "login":
                self.emit("   ⚠ 没拿到登录框（识别为 %s）。" % kind)
                self.emit("     可能门户页结构变了，或浏览器没连上校园网。本轮记为失败。")
                self.emit("     已把真实登录页打开，你可以直接在上面手动登录。")
                continue

            # ③ 逐字输入 + 真点「登录」
            self.emit("③ 在真实页面上逐字输入账号密码，鼠标点「登录」")
            try:
                self.fill_and_submit()
            except Exception as e:
                self.emit("  填表/点击出错：%s" % e)
                continue

            # ④ 读门户自己返回的结果页 —— 这是页面对认证结果最权威的表态
            wait = int(cfg.get("wait_portal_result", 30))
            self.emit("④ 等门户返回结果页（最多 %ss）…" % wait)
            rkind, rinfo = self.wait_portal_result(wait)
            if rkind == "fail":
                self.emit("   门户显示：信息页（认证被拒）→ %s" % (rinfo.get("body", "")[:90]))
                self.emit("★ 本轮失败：门户明确拒绝了这次认证。")
                continue
            self.emit("   门户显示：%s —— %s"
                      % (rinfo.get("title", "结果页"), (rinfo.get("tips") or "")[:40]))

            # ⑤ 等过「注销宽限期」再做外网复核 + 计时
            #    ★ 这一步不能省：刚注销完数据通路还通一会儿，
            #      立刻测会得出「能上网」的假象 —— 旧版 exe 就栽在这上面。
            if recheck > 0:
                self.emit("⑤ 等 %.1fs 越过注销宽限期，再实测外网（避免假成功）…" % recheck)
                sleep_cancelable(recheck)
            else:
                self.emit("⑤ 真实外网复核 + 计时…")
            ok, sec, det = self.verify(test_url)
            if ok:
                self.emit("★ 结果：成功（打开 %s 耗时 %.2f 秒）" % (test_url, sec))
                mark_pending(False)
                return True, sec, det
            self.emit("★ 本轮失败：%s" % det)

        # 两轮都没成（或会话已失效）→ 自服务
        self.emit("-" * 58)
        if fatal:
            self.emit("%s → 自动跳转自服务界面（请在那里把在线记录强制下线）。" % fatal)
        else:
            self.emit("两轮均未成功 → 自动跳转自服务界面。")
        try:
            self.open_self_service()
        except Exception as e:
            self.emit("打开自服务失败：%s" % e)
        mark_pending(False)
        return (False, None,
                (fatal + "，已跳转自服务") if fatal else "两轮登录均未成功，已跳转自服务")

    # ---------- 开机自启动：静默登录（无人值守） ----------
    def autostart(self, force=False):
        self._radio = None
        self._reminder = None
        self._deferred = False
        try:
            if self.cfg.get("wireless"):
                try:
                    from wifi_native import Radio
                    self._radio = Radio(self.emit)
                    self.emit("使用原生 WLAN 查询与事件监听")
                except (ImportError, OSError) as exc:
                    self.emit("WLAN API 暂不可用，使用备用只读查询：%s" % exc)
            return self._monitor_startup(force)
        finally:
            if self._reminder:
                self._reminder.close("监测结束")
            if self._radio:
                self._radio.close()
                self._radio = None

    def _monitor_startup(self, force=False):
        """从程序启动起监测 90 秒，认证期间继续独立检查无线连接。"""
        import ctypes
        from concurrent.futures import ThreadPoolExecutor

        cfg = self.cfg
        cfg["_boot_browser"] = True
        cfg["type_delay_ms"] = min(25, int(cfg.get("type_delay_ms", 55)))
        cfg["debug_port"] = int(cfg.get("debug_port", 9333)) + 10
        if not cfg.get("wireless"):
            ok, _, detail = self.simple_connect(force)
            return ok, detail, False

        target = cfg.get("wifi_ssid") or "CUMT_Stu"
        started = time.monotonic()
        deadline = started + 90
        next_check = started
        get_uptime = ctypes.windll.kernel32.GetTickCount64
        get_uptime.restype = ctypes.c_ulonglong
        self.emit("登录任务开始，系统已启动 %.1f 秒" % (get_uptime() / 1000))
        uptime_ms = min(120000, get_uptime())
        seen = False
        paused_at = None
        connected = False
        previous_ssid = ""
        generation = 0
        result = None
        pending = None
        last_state = ""
        rejected = False
        had_campus = False
        self.emit(APP_VERSION + " 开机被动监测，每 3 秒检查一次，网卡异常时暂停 90 秒计时")

        def authenticate(recovering):
            try:
                self._deferred = False
                if recovering and not force:
                    ok, _ = quick_online([EDGE_PROBE], timeout=1.5)
                    if ok:
                        self.emit("主接口恢复，外网验证通过，无需启动浏览器")
                        return True, 0, "恢复后已联网"
                outcome = self.simple_connect(force)
                if outcome[0]:
                    self.emit("已验证联网，距开机 %.1f 秒，距监测启动 %.1f 秒"
                              % (get_uptime() / 1000, time.monotonic() - started))
                return outcome
            finally:
                if self.browser.page is not None or self.browser.proc is not None:
                    self.finish(why="本轮开机认证结束")
                    self.browser = Browser(cfg, self.emit)

        def monitor_tick(now):
            nonlocal seen, paused_at, deadline, generation, connected, result, previous_ssid
            nonlocal had_campus
            if flight_mode_enabled():
                return "stop", "飞行模式已开启"
            try:
                interface = self._confirmed_wifi(target, cfg.get("_boot_guid"), connected)
                if not interface and paused_at is not None and cfg.get("_boot_guid"):
                    # 驱动重建主接口后 GUID 可能变化，只接管同名主接口。
                    candidate = self._read_wifi(target)
                    if candidate and candidate[1] == cfg.get("_boot_name"):
                        cfg["_boot_guid"] = candidate[0]
                        interface = candidate
                        self.emit("已重新识别主接口 %s" % candidate[1])
            except (RuntimeError, OSError):
                return "unknown", "无线状态未知，保留认证结果"
            current = ""
            intent = "unknown"
            if interface:
                guid, name, current, radio_off = interface
                if radio_off:
                    return "stop", "Wi-Fi 已关闭"
                if not cfg.get("_boot_guid"):
                    cfg["_boot_guid"] = guid
                    cfg["_boot_name"] = name
                    self.emit("监测主接口 %s [%s]" % (name, guid))
                if self._radio:
                    self._radio.guid = guid
                if current != target:
                    age = uptime_ms + (now - started) * 1000
                    intent = boot_wifi_choice(target, current, age, guid)
                    if intent == "manual":
                        return "stop", "已手动切换 Wi-Fi"
            if paused_at is not None and current == target:
                sleep_cancelable(2)
                try:
                    stable = self._read_wifi(target, guid)
                except (RuntimeError, OSError):
                    stable = None
                if not stable or stable[2] != target or stable[3]:
                    return "paused", "等待主接口稳定"
                now = time.monotonic()
            if current != target and connected:
                connected = False
                generation += 1
                result = None
            # 正常的未关联状态仍计时；驱动断线或已连接的接口消失后等待恢复。
            if not interface or (not current and (intent == "driver" or
                                                 (paused_at is not None and previous_ssid))):
                if paused_at is None:
                    paused_at = now
                return "paused", "网卡异常，暂停计时并等待 Windows 恢复"
            if paused_at is not None:
                deadline += now - paused_at
                self.emit("网卡恢复，继续监测，剩余 %.0f 秒" % max(0, deadline - now))
                paused_at = None
            previous_ssid = current
            if current == target:
                had_campus = seen = connected = True
                return "campus", "已连接 %s，检查 IP 和认证门户" % target
            if current and had_campus and intent == "auto" and not rejected:
                return "auto", "Windows 自动切换至其他网络"
            if not seen:
                try:
                    if self._radio:
                        seen = self._radio.visible(guid, target)
                        return "waiting", "已发现校园网，等待 Windows 连接" if seen else "未发现校园网，继续监测"
                    rc, networks = _netsh(["wlan", "show", "networks", "interface=" + name], timeout=2)
                    visible = re.findall(r"(?im)^[ \t]*SSID[ \t]+\d+[ \t]*[:：][ \t]*(.*)$", networks)
                    seen = not rc and target in [item.strip() for item in visible]
                except (RuntimeError, OSError):
                    return "waiting", "暂时无法扫描，继续监测"
            return "waiting", "已发现校园网，等待 Windows 连接" if seen else "未发现校园网，继续监测"

        with ThreadPoolExecutor(max_workers=1) as executor:
            while True:
                now = time.monotonic()
                if self._reminder:
                    self._reminder.tick()
                    if self._reminder.ignored or now >= self._reminder.end:
                        self._boot_stopped = True
                        reason = "用户忽略" if self._reminder.ignored else "提醒后 90 秒未连接校园网"
                        self._reminder.close(reason)
                        return None, reason + "，后台退出", False
                event = self._radio and self._radio.changed.is_set()
                if event:
                    self._radio.changed.clear()
                if event or now >= next_check or (not self._reminder and paused_at is None and now >= deadline):
                    while next_check <= now:
                        next_check += 3
                    status, state = monitor_tick(now)
                    if status == "stop":
                        self._boot_stopped = True
                        return None, state + "，停止监测", False
                    if status == "campus" and self._reminder:
                        deadline = max(deadline, min(self._reminder.end, now + 6))
                        self._reminder.close("已连接校园网")
                        self._reminder = None
                    if status == "auto" and not self._reminder:
                        self._reminder = SwitchReminder(target, previous_ssid, self.emit)
                    if state != last_state:
                        self.emit("监测 +%.0fs：%s" % (now - started, state))
                        last_state = state
                    if (status == "campus" and connected and not rejected and pending is None and result is None
                            and usable_ipv4(local_ipv4(cfg["portal_host"]))
                            and portal_reachable(cfg["portal_host"], 80, timeout=1)):
                        submitted = generation
                        pending = executor.submit(authenticate, generation > 0 or self._deferred)
                if pending is not None and pending.done():
                    try:
                        outcome = pending.result()
                    except Exception as exc:
                        outcome = False, None, "认证出错：%s" % exc
                    pending = None
                    if self._deferred:
                        self.emit("提交前未确认主接口，稍后复查")
                    elif submitted == generation:
                        result = outcome
                        self.emit("开机认证结果：%s" % result[2])
                        if not result[0] and "门户拒绝认证" in result[2]:
                            rejected = True
                            self._boot_notified = True
                            threading.Thread(target=show_boot_warning, args=(result[2],), daemon=True).start()
                if paused_at is None and now >= deadline and not self._reminder:
                    if seen and previous_ssid and previous_ssid != target and not rejected:
                        self._reminder = SwitchReminder(target, previous_ssid, self.emit)
                    else:
                        break
                sleep_cancelable(0.2)
            if pending is not None and submitted == generation:
                result = pending.result()
        self.emit("90 秒有效监测时间已结束")
        guid = cfg.get("_boot_guid")
        if guid:
            try:
                import xml.etree.ElementTree as ET
                recent = subprocess.check_output(
                    ["wevtutil", "qe", "Microsoft-Windows-NCSI/Operational",
                     "/q:*[System[(EventID=4042) and TimeCreated[timediff(@SystemTime) <= %d]]]" %
                     int((time.monotonic()-started+60)*1000), "/rd:true", "/c:32", "/f:xml",
                     "/e:Events", "/uni:true"], timeout=2, creationflags=subprocess.CREATE_NO_WINDOW)
                for ev in ET.fromstring(recent.decode("utf-16-le").lstrip("\ufeff")):
                    if guid in ET.tostring(ev, encoding="unicode").lower():
                        fields = [v.text for v in ev.findall(".//{*}Data")
                                  if v.text and v.text.isdecimal()]
                        when = ev.find("./{*}System/{*}TimeCreated").get("SystemTime")
                        self.emit("主接口 NCSI 4042 UTC %s，原始状态码 %s" % (when, fields))
            except (OSError, subprocess.SubprocessError, ET.ParseError, UnicodeError, AttributeError):
                self.emit("未能读取 NCSI 诊断记录")
        if result is not None:
            if (not result[0] and not rejected and connected and
                    not self._boot_network_changed() and quick_online([EDGE_PROBE], timeout=2)[0]):
                return True, "提示前复核外网成功", False
            return result[0], result[2], False
        if connected:
            return False, "已连接校园网，但未能确认 IP 或认证门户可用", False
        return None, "未连接校园网，静默退出", False

    def selftest(self):
        cfg = self.cfg
        page = self._page()
        page.navigate(cfg.get("portal_home"), timeout=15)
        sleep_cancelable(1.5)
        info = page.info() or {}
        kind, _ = self.sniff()
        self.emit("浏览器：%s" % os.path.basename(find_browser(cfg)))
        self.emit("调试端口：%s" % cfg.get("debug_port"))
        self.emit("当前地址：%s" % info.get("href", ""))
        self.emit("页面标题：%s" % info.get("title", ""))
        self.emit("识别类型：%s" % kind)
        self.emit("元素探测：")
        self.emit("   学号输入框  input[name=DDDDD][type=text]   : %s" % info.get("hasAccount"))
        self.emit("   密码输入框  input[name=upass][type=password]: %s" % info.get("hasPassword"))
        self.emit("   登录按钮    input[name=\"0MKKey\"]            : %s" % info.get("hasSubmit"))
        self.emit("   运营商下拉  select[name=ISP_select]         : %s  %s"
                  % (info.get("hasCarrier"), info.get("carrierOptions")))
        self.emit("   注销按钮    input[name=logout]              : %s" % info.get("hasLogout"))
        return True


# ======================================================================
#  六、配置
# ======================================================================
def load_config():
    cfg = dict(DEFAULT_CONFIG)
    # 迁移旧配置里的账号密码（只读，不改动旧文件）
    legacy = {}
    for lp in _unique_paths(LEGACY_CONFIGS):
        if os.path.exists(lp):
            try:
                with open(lp, "r", encoding="utf-8-sig") as f:
                    legacy.update(json.load(f))
            except Exception:
                pass
    # ★ 配置读取：**倒序**合并，让 CONFIG_SEARCH 里靠前的那份（程序旁边）最终胜出；
    #   靠后的（%LOCALAPPDATA%）只用来补前面缺的字段 —— 这就是"搬到别的位置也不丢账号"。
    for cp in reversed(CONFIG_SEARCH):
        if os.path.exists(cp):
            try:
                with open(cp, "r", encoding="utf-8-sig") as f:
                    cfg.update(json.load(f))
            except Exception:
                pass
    for key in ("account", "password_b64"):
        if not cfg.get(key) and legacy.get(key):
            cfg[key] = legacy[key]
    if legacy.get("portal_host") and not cfg.get("portal_host"):
        cfg["portal_host"] = legacy["portal_host"]
    # 关键：门户真实登录页的运营商取值是 @unicom（不是旧的 @lt）
    if cfg.get("carrier") in ("@lt", "@xyw", "@dx"):
        cfg["carrier"] = "@unicom"
    legacy_test_url = "http://www.baidu.com/"
    if cfg.get("test_url") == legacy_test_url:
        cfg["test_url"] = DEFAULT_TEST_URL
    cfg["test_urls"] = list(dict.fromkeys(
        [cfg.get("test_url") or DEFAULT_TEST_URL] +
        [DEFAULT_TEST_URL if url == legacy_test_url else url
         for url in cfg.get("test_urls", []) or []]))
    return cfg


def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8", newline="\n") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def setup_cli(cfg):
    print("=== 命令行配置（直接回车 = 保持原值）===")
    print("账号  当前=%s" % cfg.get("account"))
    v = input("新账号: ").strip()
    if v:
        cfg["account"] = v
    print("密码  当前=%s" % ("*" * len(base64.b64decode(cfg.get("password_b64") or "")) if cfg.get("password_b64") else "未设置"))
    v = input("新密码: ").strip()
    if v:
        cfg["password_b64"] = base64.b64encode(v.encode("utf-8")).decode("ascii")
    print("运营商可选：")
    for i, (label, val) in enumerate(CARRIER_CHOICES):
        print("   %d) %-22s %s" % (i + 1, label, val))
    print("当前=%s" % cfg.get("carrier"))
    v = input("选择序号或直接输入值（回车跳过）: ").strip()
    if v:
        if v.isdigit() and 1 <= int(v) <= len(CARRIER_CHOICES):
            cfg["carrier"] = CARRIER_CHOICES[int(v) - 1][1]
        else:
            cfg["carrier"] = v
    print("测试站点 当前=%s" % cfg.get("test_url"))
    v = input("新测试站点（回车跳过）: ").strip()
    if v:
        cfg["test_url"] = v
    save_config(cfg)
    print("\n已保存到 %s" % CONFIG_FILE)
    return cfg


# ======================================================================
#  六·五、开机自启动（Windows 注册表 HKCU\...\Run）
# ======================================================================
# ★ 2026-10-11 v4.1（用户要求）：加开机自启动。
#
#   为什么用注册表 Run 项，而不是往「启动」文件夹丢快捷方式：
#     ① 不需要管理员权限（HKCU 写的是当前用户自己的配置）；
#     ② 就一条字符串，程序自己就能开关，不用生成 .lnk 文件；
#     ③ 会出现在「任务管理器 → 启动」里，你随时看得见，也能自己禁用；
#     ④ 搬移程序后重开一次开关即可，注册表里存的是绝对路径。
#
#   注册的完整命令形如（打包后的 GUI 版）：
#         "C:\...\校园网自动登录.exe" --autostart
#   开机登录后由 Windows 拉起它 → 走 --autostart 分支 → 静默把网连上 → 自己退出。
# ----------------------------------------------------------------------
AUTOSTART_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_NAME = "校园网自动登录"      # 「任务管理器 → 启动」里显示的就是这个名字
GUI_EXE_NAME = "校园网自动登录.exe"    # 打包后 GUI 版的文件名（与交付目录里的一致）


def _autostart_target():
    """返回开机要拉起的 (可执行文件绝对路径, 参数列表)。

      · 打包版      → 就是 exe 自己；
      · 命令行版    → 若旁边有 GUI 版就先用它（CLI 版带控制台，开机时会闪一个黑窗）；
      · 源码方式跑  → 找同目录的 pythonw.exe（无控制台）来跑本脚本。
    """
    exe = os.path.abspath(sys.executable)
    if getattr(sys, "frozen", False):
        if os.path.basename(exe).lower() != GUI_EXE_NAME.lower():
            sib = os.path.join(os.path.dirname(exe), GUI_EXE_NAME)
            if os.path.exists(sib):
                return sib, ["--autostart"]
        return exe, ["--autostart"]
    py = exe
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        py = pyw
    return py, [os.path.abspath(__file__), "--autostart"]


def _q(s):
    """给命令行参数加引号（路径带空格时不加就会解析错）。"""
    return '"%s"' % s if (" " in s or not s) else s


def autostart_command():
    """拼出注册表里那条命令行（含 --autostart）。"""
    exe, args = _autostart_target()
    return " ".join([_q(exe)] + [_q(a) for a in args])


def _norm_cmdline(s):
    """把一条启动命令行规范化，只为了「比一比是不是同一条」：
    去掉引号、统一斜杠方向与大小写、把连续空白压成一个空格。

    ★ 2026-10-11 v4.2 加的。原先 `points_here` 只比**文件名**：
          os.path.basename(exe).lower() in cur.lower()
      于是「C:\\A\\校园网自动登录.exe」和「D:\\B\\校园网自动登录.exe」会被判成同一个，
      把文件夹搬到别的电脑/别的盘之后照样显示「是否指向本程序：是」——**骗人**。
      而这句提示恰恰是搬家后最需要看的东西（要据此决定是否重设开机自启动）。
      改成比整条命令，目录不同就不再相等。
    """
    if not s:
        return ""
    t = s.replace('"', " ").replace("/", "\\")
    t = os.path.normcase(t)
    return " ".join(t.split())


def _winreg_mod():
    """拿 winreg（只在 Windows 有）。拿不到返回 None，不抛异常。"""
    try:
        import winreg as _w
        return _w
    except Exception:
        return None


def autostart_read():
    """读注册表里当前登记的命令；没登记（或读不到）返回 ""。"""
    wr = _winreg_mod()
    if wr is None:
        return ""
    try:
        with wr.OpenKey(wr.HKEY_CURRENT_USER, AUTOSTART_KEY, 0, wr.KEY_READ) as k:
            val, _t = wr.QueryValueEx(k, AUTOSTART_NAME)
            return val or ""
    except Exception:
        return ""


def _scheduler(*args):
    return subprocess.run(["schtasks.exe", *args], capture_output=True,
                          creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)


def _task_command():
    import xml.etree.ElementTree as ET
    result = _scheduler("/Query", "/TN", AUTOSTART_NAME, "/XML")
    if result.returncode:
        return ""
    # schtasks 输出重定向时可能使用当前代码页，XML 声明仍为 UTF-16。
    raw = result.stdout
    if raw.startswith((b"\xff\xfe", b"\xfe\xff", b"<\x00")):
        xml = raw.decode("utf-16")
    else:
        try:
            xml = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            xml = raw.decode("mbcs")
    doc = ET.fromstring(xml)
    if doc.findtext("./{*}Settings/{*}Enabled") == "false":
        return ""
    action = doc.find("./{*}Actions/{*}Exec")
    if action is None:
        return ""
    return (_q(action.findtext("{*}Command", "")) + " " +
            action.findtext("{*}Arguments", "")).strip()


def _register_login_task():
    # 仅当前用户登录时执行，无密码、无管理员权限、不限制电池供电。
    user = subprocess.check_output(["whoami.exe", "/user", "/fo", "csv", "/nh"],
                                   creationflags=subprocess.CREATE_NO_WINDOW, timeout=5)
    sid = re.search(rb"S-1-[0-9-]+", user).group().decode("ascii")
    exe, args = _autostart_target()
    arguments = subprocess.list2cmdline(args)
    xml = f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers><LogonTrigger><Enabled>true</Enabled><UserId>{sid}</UserId></LogonTrigger></Triggers>
  <Principals><Principal id="User"><UserId>{sid}</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>4</Priority>
  </Settings>
  <Actions Context="User"><Exec>
    <Command>{xml_escape(exe)}</Command><Arguments>{xml_escape(arguments)}</Arguments>
    <WorkingDirectory>{xml_escape(os.path.dirname(exe))}</WorkingDirectory>
  </Exec></Actions>
</Task>"""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "login.xml")
        with open(path, "w", encoding="utf-16") as f:
            f.write(xml)
        result = _scheduler("/Create", "/TN", AUTOSTART_NAME, "/XML", path, "/F")
    if result.returncode:
        raise RuntimeError(result.stderr.decode("mbcs", "replace").strip() or "创建计划任务失败")


def autostart_status():
    try:
        task = _task_command()
    except Exception as exc:
        log("读取计划任务失败：%s" % exc)
        task = ""
    cur = task or autostart_read()
    exp = autostart_command()
    return {"enabled": bool(cur), "command": cur, "expected": exp,
            "source": "登录计划任务" if task else "注册表" if cur else "未设置",
            "exe": _autostart_target()[0],
            "points_here": bool(cur) and _norm_cmdline(cur) == _norm_cmdline(exp)}


def set_autostart(on):
    """界面和命令行共用，迁移旧 Run 启动项，避免重复登录。"""
    try:
        if on:
            _register_login_task()
            if _norm_cmdline(_task_command()) != _norm_cmdline(autostart_command()):
                return False, "登录任务路径校验失败"
        elif _task_command():
            if _scheduler("/Delete", "/TN", AUTOSTART_NAME, "/F").returncode:
                return False, "无法移除登录计划任务"
        if autostart_read():
            wr = _winreg_mod()
            with wr.OpenKey(wr.HKEY_CURRENT_USER, AUTOSTART_KEY, 0, wr.KEY_SET_VALUE) as key:
                wr.DeleteValue(key, AUTOSTART_NAME)
        if autostart_status()["enabled"] != on:
            return False, "自启动状态校验失败"
        return True, "已开启当前用户登录任务" if on else "已关闭开机监测"
    except Exception as exc:
        return False, "计划任务设置失败：%s" % exc



# ---- 开机静默判定用的两个「不开浏览器」的轻量探针 ----

def portal_reachable(host, port=80, timeout=3.0):
    """校园网认证服务器（门户）连得上吗？—— 用来判断"现在到底在不在校园网里"。"""
    if not host:
        return False
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


def quick_online(urls=None, timeout=4.0, evidence=None):
    """**不开浏览器**地判断「外网是不是真的通」。返回 (是否在线, 说明)。

    ★ v4.5：多了一个可选的 evidence（dict）。被 AC 拦截时，把「它把我们弹过去的
      那个地址」原样记进去 —— 那个地址**就是它自己给的登录页地址**，带着
      wlanuserip / wlanacname / mac。开机流程拿到它就能直接上真实登录页，
      不必再开一个浏览器去"探"一遍（实测那一趟要花 25 秒左右）。

    做法：直接发内置 HTTP 请求，同时看两件事 ——
      ① 状态码是不是 2xx；
      ② **最终地址的主机名有没有被换掉**。
    第 ② 条是关键：校园网未认证时会把请求 302 到门户页，而那个拦截页
    返回的**也是 200** —— 只看状态码会把"被拦"误判成"能上网"。

    ★ 这个探针只用于"提前退出"的优化，所以**尽量保守**：只要没有明确证据，
      就返回 False，让上层去走完整的浏览器登录流程（那才是权威判据）。
      换句话说，它判 True 可信（真的打开了外网），判 False 只是"不确定"。
    """
    urls = [u for u in (urls or []) if u] or [DEFAULT_TEST_URL]
    head = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    # 使用直连，避免将代理可用误判为本机认证成功。
    urls = list(dict.fromkeys(urls))
    openers = [("直连", _NO_PROXY_OPENER)]
    last = "未测试"
    for tag, op in openers:
        for u in urls:
            t0 = time.time()
            try:
                req = urllib.request.Request(u, headers=head)
                r = op.open(req, timeout=timeout)
                code = int(getattr(r, "status", 200) or 200)
                final = r.geturl() or u
                try:
                    r.read(512)
                except Exception:
                    pass
                r.close()
            except urllib.error.HTTPError as e:
                last = "%s 返回 HTTP %s" % (u, getattr(e, "code", "?"))
                continue
            except Exception as e:
                last = "%s 打不开（%s）" % (u, type(e).__name__)
                continue
            try:
                h_from = (urllib.parse.urlsplit(u).hostname or "").lower()
                h_to = (urllib.parse.urlsplit(final).hostname or "").lower()
            except Exception:
                h_from = h_to = ""
            if h_from and h_to and h_from != h_to:
                # 被跳到了别的主机 → 典型的就是被校园网拦到门户认证页
                last = "%s 被跳转到 %s（像是校园网拦截页）" % (h_from, h_to)
                # ★ v4.5：这一趟的"最终地址"就是 AC 自己给的登录页地址
                #   （带 wlanuserip / wlanacname / mac）。顺手抄下来交给调用方，
                #   后面就能省掉"再开浏览器探一遍 AC 参数"那一整段。
                if isinstance(evidence, dict) and "wlanuserip=" in final:
                    evidence["intercepted"] = True
                    evidence["final"] = final
                    evidence["from"] = u
                    return False, last
                continue
            if "generate_204" in u and code != 204:
                last = "探测页未返回预期的 204"
                continue
            if code == 204 or 200 <= code < 300:
                return True, "%s 正常打开（HTTP %s，%.2f 秒，%s）" % (
                    u, code, time.time() - t0, tag)
            last = "%s 返回 HTTP %s" % (u, code)
    return False, last


# ======================================================================
#  七、图形界面
# ======================================================================
# ★ 2026-10-11 v4.0：整个界面重写。原版是"一个 LabelFrame + 一排系统按钮 +
#   20 行日志框"的朴素样子，这次按用户要求"做好看一点"，改成：
#     ・顶部深蓝标题条（左边放校徽 + 程序名，右上角放版本号）
#     ・白卡片分区（状态 / 账号信息 / 操作 / 日志），1px 淡描边
#     ・按钮扁平化 + 鼠标悬停变色；「登录」做成主按钮（深蓝实底）
#     ・状态卡左侧一条竖色条，随结论变色（待机蓝 / 进行中橙 / 成功绿 / 失败红）
#     ・日志区按 ✓ ✗ ⚠ 自动着色，高度从 20 行缩到 8 行
#   全部只用 tk 自己画，不引入任何第三方 GUI 库，也不加载外部图片。
# ----------------------------------------------------------------------

# 配色：主色取校徽那个深蓝，底色是极浅的冷灰蓝
UI_BG = "#eef2f7"          # 页面底色
UI_CARD = "#ffffff"        # 卡片底
UI_LINE = "#d7e0ea"        # 卡片描边
UI_HEAD = "#1f4e79"        # 顶部标题条
UI_HEAD_SUB = "#b9d0e6"    # 标题条上的次要文字
UI_TITLE = "#1f4e79"       # 小标题
UI_TEXT = "#2b3a4a"        # 正文
UI_MUTED = "#7b8a9a"       # 次要说明
UI_FIELD = "#fbfdff"       # 输入框底
UI_BTN = "#f6fafd"         # 次级按钮
UI_BTN_H = "#e6f0fa"       # 次级按钮悬停
UI_BTN_LINE = "#c9d8e6"    # 按钮/输入框描边
UI_OK = "#1a8f4a"
UI_WARN = "#c77700"
UI_ERR = "#c0392b"
UI_DIS = "#e6ecf3"         # 按钮禁用态底色
UI_DIS_FG = "#a8b6c4"

# 字体族候选（列出来的第一个不一定真装了，运行时探一次）
UI_FONTS = ("Microsoft YaHei UI", "Microsoft YaHei", "微软雅黑", "Segoe UI", "Arial")
UI_MONOS = ("Cascadia Mono", "Consolas", "Courier New", "Courier")

# ----------------------------------------------------------------------
# 窗口图标 = 中国矿业大学校徽
# ----------------------------------------------------------------------
# ★ 为什么把图标**数据**写死在脚本里，而不是读同目录的 .ico：
#   单文件 EXE 被单独拷到别的文件夹（没带上 .ico）时，标题栏/任务栏照样要有图标。
#   所以这里内嵌两段 base64 PNG：
#     EMBLEM_PNG_B64   64x64 原样校徽 → 给 root.iconphoto()（窗口 + 任务栏）
#     EMBLEM_BADGE_B64 52x52「白底圆徽」→ 给深蓝标题条上的那个小徽标
#       （校徽本身是深蓝的，直接压在深蓝标题条上会糊成一片，故衬白圆底）
#   资源来源：https://www.cumt.edu.cn/images/favicon.ico（302x302 圆形校徽 PNG）
#   转换脚本见 校园网诊断/_work/make_icon.py（Pillow：裁白边 → 多尺寸 .ico → PNG）
# <<< EMBLEM_DATA_BEGIN >>>
EMBLEM_PNG_B64 = (
    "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"
    "e2DWoroCtPgAAAAASUVORK5CYII="
)
EMBLEM_BADGE_B64 = (
    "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"
)
# <<< EMBLEM_DATA_END >>>

# 保活列表：tk.PhotoImage 若没有 Python 侧引用会被 GC 掉，图标随即变空白
_ICON_REFS = []


def _pick_family(root, wanted):
    """挑一个本机真的装了的字体族（否则 tk 会静默回落到很丑的默认字体）。"""
    try:
        from tkinter import font as _tkfont
        have = set(_tkfont.families(root))
        for w in wanted:
            if w in have:
                return w
    except Exception:
        pass
    return "TkDefaultFont"


def _apply_emblem_icon(root, tk):
    """把校徽设成窗口/任务栏图标。"""
    try:
        img = tk.PhotoImage(data=EMBLEM_PNG_B64)
        root.iconphoto(True, img)
        _ICON_REFS.append(img)
    except Exception:
        pass


def run_gui(cfg):
    import tkinter as tk
    from tkinter import ttk, scrolledtext

    root = tk.Tk()
    root.title(APP_TITLE)
    root.configure(bg=UI_BG)

    fam = _pick_family(root, UI_FONTS)
    mono = _pick_family(root, UI_MONOS)
    _apply_emblem_icon(root, tk)

    # ---- ttk 换成 clam 主题 ----
    # ★ Windows 默认的 vista 主题**不认颜色**（设了 background 也没用），
    #   下拉框/滚动条要跟着界面配色走，必须换 clam 再逐项 configure。
    try:
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TCombobox",
                        fieldbackground=UI_FIELD, background=UI_FIELD,
                        foreground=UI_TEXT, arrowcolor=UI_TITLE,
                        bordercolor=UI_BTN_LINE, lightcolor=UI_BTN_LINE,
                        darkcolor=UI_BTN_LINE, padding=3,
                        selectbackground=UI_FIELD, selectforeground=UI_TEXT)
        style.map("TCombobox",
                  fieldbackground=[("readonly", UI_FIELD)],
                  background=[("readonly", UI_FIELD)])
        style.configure("TScrollbar", background=UI_LINE, troughcolor=UI_CARD,
                        bordercolor=UI_CARD, arrowcolor=UI_TITLE,
                        lightcolor=UI_LINE, darkcolor=UI_LINE)
        style.configure("TCheckbutton", background=UI_BG, foreground=UI_TEXT,
                        focuscolor=UI_BG)
        style.map("TCheckbutton", background=[("active", UI_BG)])
    except Exception:
        style = None

    msg_q = queue.Queue()
    state = {"net": None, "busy": False, "stopping": False}

    # ==================== 顶部：深蓝标题条 ====================
    head = tk.Frame(root, bg=UI_HEAD, height=66)
    head.pack(fill="x")
    head.pack_propagate(False)
    try:
        badge = tk.PhotoImage(data=EMBLEM_BADGE_B64)
        _ICON_REFS.append(badge)
        tk.Label(head, image=badge, bg=UI_HEAD, bd=0).pack(
            side="left", padx=(16, 12), pady=7)
    except Exception:
        pass
    htxt = tk.Frame(head, bg=UI_HEAD)
    htxt.pack(side="left")
    tk.Label(htxt, text=APP_TITLE, bg=UI_HEAD, fg="#ffffff",
             font=(fam, 15, "bold")).pack(anchor="w")
    tk.Label(htxt, text=APP_SUBTITLE, bg=UI_HEAD, fg=UI_HEAD_SUB,
             font=(fam, 9)).pack(anchor="w")
    tk.Label(head, text=APP_VERSION, bg=UI_HEAD, fg=UI_HEAD_SUB,
             font=(fam, 9)).pack(side="right", padx=16)

    top = tk.Frame(root, bg=UI_BG)
    top.pack(fill="x", padx=12, pady=(10, 8))
    top.columnconfigure(1, weight=1)
    st = tk.Frame(top, bg=UI_BG)
    st.grid(row=0, column=1, padx=8)
    badge = tk.Canvas(st, width=178, height=76, bg=UI_BG, bd=0,
                      highlightthickness=0)
    badge.pack()

    def draw_status(main, color):
        title = main.lstrip("✅❌⚠️ ").replace("正在「注销 → 重登」…", "正在重登…")
        title = {
            "登录成功，已连接": "登录成功\n已连接",
            "开机自启动设置失败": "开机自启动\n设置失败",
            "开机自启动已开启": "开机自启动\n已开启",
            "开机自启动已关闭": "开机自启动\n已关闭",
            "正在打开自服务网站…": "正在打开\n自服务网站",
            "已请求打开登录页面": "已请求打开\n登录页面",
            "自服务网站已打开": "自服务网站\n已打开",
            "门户显示已下线": "门户显示\n已下线",
            "门户注销未确认": "门户注销\n未确认",
            "浏览器未打开": "浏览器\n未打开",
            "浏览器已关闭": "浏览器\n已关闭",
        }.get(title, title)
        busy = title.startswith("正在")
        palette = {
            UI_OK: ("#d9f3e8", "#116649"),
            UI_ERR: ("#fce2e3", "#a72e3b"),
            UI_WARN: ("#fff0d4", "#87520d"),
            UI_MUTED: ("#e0e6ee", "#485e73"),
        }
        fill, ink = palette.get(color, ("#dce9f9", "#24568b"))
        if busy:
            fill, ink = "#dce9f9", "#24568b"
        badge.delete("all")
        label = badge.create_text(112, 38, text=title, font=("SimHei", -19),
                                  width=112, justify="center", fill=ink)
        _, y0, _, y1 = badge.bbox(label)
        height = max(60, y1 - y0 + 14)
        center = max(76, height) // 2
        badge.configure(height=max(76, height))
        text_width = badge.bbox(label)[2] - badge.bbox(label)[0]
        icon_x = round((170 - text_width - 44) / 2 + 16)
        badge.coords(label, 111, center)
        symbol = "busy" if busy else "ok" if color == UI_OK else (
            "alert" if color in (UI_ERR, UI_WARN) else "clock")
        badge.photo = status_image(height, fill, ink, symbol, icon_x)
        badge.create_image(89, center, image=badge.photo)
        badge.tag_raise(label)

    from functools import lru_cache

    @lru_cache(maxsize=24)
    def status_image(height, fill, ink, symbol, icon_x):
        # 对圆角及图标边界按 6×6 子像素覆盖率混色，文字由系统字体渲染。
        width = 170
        background, body, stroke = [bytes.fromhex(c[1:]) for c in (UI_BG, fill, ink)]
        pixels = bytearray(body * width * height)
        segments = {
            "clock": [(0,-8,0,0), (0,0,6,4)],
            "ok": [(-7,0,-2,5), (-2,5,7,-5)],
            "alert": [(0,-7,0,2), (0,7,0,7)],
            "busy": [],
        }[symbol]

        def on_stroke(x, y):
            if 13**2 <= x*x+y*y <= 16**2:
                return symbol != "busy" or x <= 0 or y >= 0
            for ax, ay, bx, by in segments:
                dx, dy = bx-ax, by-ay
                t = ((x-ax)*dx + (y-ay)*dy) / max(1, dx*dx+dy*dy)
                t = max(0, min(1, t))
                if (x-ax-t*dx)**2 + (y-ay-t*dy)**2 <= 1.6**2:
                    return True
            return False

        def blend(x, y, color, coverage):
            offset = (y*width + x)*3
            pixels[offset:offset+3] = bytes(
                (a*(36-coverage)+b*coverage+18)//36 for a,b in zip(body,color))

        offsets = [(i+0.5)/6 for i in range(6)]
        radius = 24
        for y in range(radius):
            for x in range(radius):
                count = sum((x+u-radius)**2+(y+v-radius)**2 > radius**2
                            for u in offsets for v in offsets)
                for px in (x,width-1-x):
                    for py in (y,height-1-y):
                        blend(px,py,background,count)
        for y in range(-16,16):
            for x in range(-16,16):
                count = sum(on_stroke(x+u,y+v) for u in offsets for v in offsets)
                blend(icon_x+x,height//2+y,stroke,count)
        header = ("P6 %d %d 255\n" % (width,height)).encode("ascii")
        return tk.PhotoImage(data=header+pixels, format="PPM")

    draw_status("待机", UI_TITLE)
    # ==================== 账号卡 ====================
    ac = tk.Frame(top, bg=UI_CARD, highlightbackground=UI_LINE,
                  highlightthickness=1)
    ac.grid(row=0, column=0, sticky="nw", padx=(0, 4))
    tk.Label(ac, text="账号信息", bg=UI_CARD, fg=UI_TITLE,
             font=(fam, 10, "bold")).grid(row=0, column=0, columnspan=6,
                                          sticky="w", padx=12, pady=(8, 0))

    var_account = tk.StringVar(value=cfg.get("account", ""))
    try:
        _pwd = base64.b64decode((cfg.get("password_b64") or "") + "==").decode(
            "utf-8", "replace")
    except Exception:
        _pwd = ""
    var_password = tk.StringVar(value=_pwd)
    carrier_codes = dict(CARRIER_CHOICES)
    carrier_names = {code: label for label, code in CARRIER_CHOICES}
    saved_code = cfg.get("carrier", "@unicom")
    var_carrier = tk.StringVar(value=carrier_names.get(saved_code, "其他运营商"))
    var_test = tk.StringVar(value=cfg.get("test_url", DEFAULT_TEST_URL))
    var_headless = tk.BooleanVar(value=bool(cfg.get("headless")))
    var_wireless = tk.BooleanVar(value=bool(cfg.get("wireless")))

    def mk_lbl(parent, text):
        return tk.Label(parent, text=text, bg=UI_CARD, fg=UI_TEXT, font=(fam, 9))

    def mk_entry(parent, var, width, show=None):
        return tk.Entry(parent, textvariable=var, width=width, show=show,
                        font=(fam, 10), relief="flat", bd=0,
                        highlightthickness=1, highlightbackground=UI_BTN_LINE,
                        highlightcolor=UI_TITLE, bg=UI_FIELD, fg=UI_TEXT,
                        insertbackground=UI_TITLE, disabledbackground=UI_DIS,
                        disabledforeground=UI_DIS_FG)

    mk_lbl(ac, "学号").grid(row=1, column=0, sticky="e", padx=(12, 6), pady=(4, 6))
    mk_entry(ac, var_account, 15).grid(row=1, column=1, sticky="w",
                                       pady=(4, 6), ipady=4)

    mk_lbl(ac, "密码").grid(row=1, column=2, sticky="e", padx=(18, 6),
                            pady=(4, 6))
    pwd_box = tk.Frame(ac, bg=UI_CARD)
    pwd_box.grid(row=1, column=3, sticky="w", pady=(4, 6))
    PWD_MASK = "\u2022"          # 用圆点代替星号，观感好一些
    ent_pwd = mk_entry(pwd_box, var_password, 14, show=PWD_MASK)
    ent_pwd.pack(side="left", ipady=4)

    def toggle_pwd():
        """密码 显示 / 隐藏 切换（v4.0 用户要求）。"""
        if ent_pwd.cget("show"):
            ent_pwd.configure(show="")
            eye.configure(text="隐藏")
        else:
            ent_pwd.configure(show=PWD_MASK)
            eye.configure(text="显示")

    eye = tk.Button(pwd_box, text="显示", command=toggle_pwd, font=(fam, 8),
                    relief="flat", bd=0, bg=UI_BTN, fg=UI_TEXT, cursor="hand2",
                    padx=8, pady=3, activebackground=UI_BTN_H,
                    activeforeground=UI_TEXT, highlightthickness=1,
                    highlightbackground=UI_BTN_LINE)
    eye.pack(side="left", padx=(6, 0))

    mk_lbl(ac, "运营商").grid(row=2, column=0, sticky="e", padx=(12, 6),
                              pady=(0, 10))
    ttk.Combobox(ac, textvariable=var_carrier, width=13, state="readonly",
                 values=list(carrier_codes), font=(fam, 9)).grid(
        row=2, column=1, sticky="w", pady=(0, 10))

    mk_lbl(ac, "验证网站").grid(row=2, column=2, sticky="e",
                              padx=(8, 6), pady=(0, 10))
    mk_entry(ac, var_test, 23).grid(row=2, column=3, sticky="w",
                                  padx=(0, 8), pady=(0, 10), ipady=3)

    # ==================== 操作按钮 ====================
    btns = tk.Frame(root, bg=UI_BG)
    btns.pack(fill="x", padx=12)
    row1 = tk.Frame(btns, bg=UI_BG)
    row1.pack(fill="x")
    row2 = tk.Frame(root, bg=UI_BG)

    _btn_specs = {}          # btn -> (常态底色, 常态字色)，用于忙碌后还原

    def mkb(parent, text, cmd, primary=False, w=None, small=False):
        bg_n = UI_TITLE if primary else UI_BTN
        fg_n = "#ffffff" if primary else UI_TEXT
        b = tk.Button(parent, text=text, command=cmd, cursor="hand2",
                      font=(fam, 8) if small else
                      ((fam, 10, "bold") if primary else (fam, 9)),
                      relief="flat", bd=0,
                      padx=10 if small else (16 if primary else 12),
                      pady=3 if small else 7,
                      bg=bg_n, fg=fg_n,
                      activebackground="#2a6295" if primary else UI_BTN_H,
                      activeforeground="#ffffff" if primary else UI_TEXT,
                      disabledforeground=UI_DIS_FG,
                      highlightthickness=0 if primary else 1,
                      highlightbackground=UI_BTN_LINE)
        if w:
            b.configure(width=w)

        def _enter(_e):
            if str(b["state"]) != "disabled":
                b.configure(bg="#2a6295" if primary else UI_BTN_H)

        def _leave(_e):
            if str(b["state"]) != "disabled":
                b.configure(bg=bg_n)
        b.bind("<Enter>", _enter)
        b.bind("<Leave>", _leave)
        _btn_specs[b] = (bg_n, fg_n)
        return b

    btn_login = mkb(row1, "登录", None, primary=True)
    btn_logout = mkb(row1, "注销", None)
    for column, button in enumerate((btn_login, btn_logout)):
        button.configure(font=(fam, 10, "bold"), padx=8, pady=4)
        button.grid(row=0, column=column, rowspan=2, sticky="nsew", padx=(0, 8))
        row1.columnconfigure(column, weight=3, uniform="actions")

    btn_portal = mkb(row1, "打开登录页面", None, small=True)
    btn_self = mkb(row1, "打开自服务网站", None, small=True)
    btn_service_logout = mkb(row1, "自服务注销", None, small=True)
    btn_relogin = mkb(row1, "注销后重登", None, small=True)
    btn_check = mkb(row1, "检查状态", None, small=True)
    btn_close = mkb(row1, "关闭浏览器", None, small=True)
    for index, button in enumerate((btn_portal, btn_self, btn_service_logout,
                                    btn_relogin, btn_check, btn_close)):
        row, column = divmod(index, 3)
        row1.columnconfigure(column + 2, weight=2, uniform="actions")
        button.configure(font=(fam, 8), padx=3, pady=1)
        button.grid(row=row, column=column + 2, sticky="nsew",
                    padx=(0, 6 if column < 2 else 0), pady=(0, 4 if row == 0 else 0))

    btn_stop = mkb(row2, "停止", None, small=True)
    btn_save = mkb(row2, "保存配置", None, small=True)
    for b in (btn_stop, btn_save):
        b.pack(side="left", padx=(0, 8))
    btn_stop.configure(bg=UI_DIS, fg=UI_DIS_FG, activebackground="#a5342a",
                       activeforeground="#ffffff", state="disabled")
    _btn_specs[btn_stop] = (UI_ERR, "#ffffff")

    # ---- 开机自启动（v4.1 用户要求）----
    #   勾上 = 往注册表 HKCU\...\Run 写一条 "…exe" --autostart（不需要管理员）；
    #   勾选框的状态**以注册表为准**（程序启动时读一次，改完再读回来复核）。
    var_autostart = tk.BooleanVar(value=bool(autostart_status()["enabled"]))
    def refresh_startup_label():
        st = autostart_status()
        cb_auto.configure(fg=UI_WARN if st["enabled"] and not st["points_here"] else UI_TEXT)

    def on_toggle_autostart():
        want = bool(var_autostart.get())
        ok, note = set_autostart(want)
        if ok:
            emit("✓ 开机自启动：%s" % note)
            set_status("开机自启动已开启" if want else "开机自启动已关闭", note,
                       UI_OK if want else UI_TITLE)
        else:
            var_autostart.set(not want)      # 没成功就把钩退回去，别骗人
            emit("✗ 开机自启动设置失败：%s" % note)
            set_status("开机自启动设置失败", note, UI_ERR)
        refresh_startup_label()

    def mkc(parent, text, var, cmd=None):
        """勾选框。

        ★ 2026-10-11 实测改的：原先是 ttk.Checkbutton，而上面为了让下拉框/滚动条
          认颜色把主题换成了 clam —— clam 把「已勾选」的指示器画成了一个 **✕（叉）**。
          截图放大后看得很清楚（见 问题诊断与修复.md §17.9）。
          中文界面里"叉"普遍被读成"关闭/取消"，在这里意思正好**反了**：
          勾上"开机自动登录"显示的却像"关掉它"，是非常容易造成误解的那种错。
          换成经典 tk.Checkbutton（系统原生方框 + 对勾）就没这个问题。
        """
        return tk.Checkbutton(parent, text=text, variable=var, command=cmd,
                              bg=UI_BG, fg=UI_TEXT, activebackground=UI_BG,
                              activeforeground=UI_TEXT, selectcolor=UI_CARD,
                              font=(fam, 9), bd=0, relief="flat", cursor="hand2",
                              highlightthickness=0, padx=0, pady=0)

    options = tk.Frame(row2, bg=UI_BG)
    cb_auto = mkc(options, "开机监测校园网", var_autostart,
                  on_toggle_autostart)
    cb_auto.pack(side="right")

    # ★ v5.0：有线 / 无线连接方式。勾上 = 无线，程序会先自动连接 CUMT_Stu
    #   再探外网；不勾 = 有线，直接探外网。勾选状态即时落盘（不再需要另点保存）。
    def on_toggle_wireless():
        want = bool(var_wireless.get())
        cfg["wireless"] = want
        try:
            save_config(cfg)
        except Exception as e:
            emit("✗ 保存连接方式失败：%s" % e)
        emit("连接方式：%s" % ("无线（开机等待 Windows 连接）" if want else "有线（直连）"))
        set_status("已设为%s" % ("无线" if want else "有线"),
                   "开机等待 Windows 连接，手动登录可主动连接校园网", UI_OK)

    mkc(options, "无线模式", var_wireless,
        on_toggle_wireless).pack(side="right", padx=(0, 14))

    # ★ v5.0：无界勾选即时落盘，不再需要另点「保存配置」。
    def on_toggle_headless():
        cfg["headless"] = bool(var_headless.get())
        try:
            save_config(cfg)
        except Exception as e:
            emit("✗ 保存无界设置失败：%s" % e)

    mkc(options, "隐藏浏览器", var_headless,
        on_toggle_headless).pack(side="right", padx=(0, 14))

    # 忙碌时要禁用的按钮（保存/关浏览器/清空日志 一直可用）
    LOCKABLE = (btn_login, btn_relogin, btn_logout, btn_portal, btn_self, btn_service_logout, btn_check)

    # ==================== 日志卡 ====================
    lc = tk.Frame(root, bg=UI_CARD, highlightbackground=UI_LINE,
                  highlightthickness=1)
    lc.pack(fill="x", padx=12, pady=(8, 8))
    lh = tk.Frame(lc, bg=UI_CARD)
    lh.pack(fill="x", padx=8, pady=(3, 1))
    tk.Label(lh, text="运行日志", bg=UI_CARD, fg=UI_TITLE,
             font=(fam, 10, "bold")).pack(side="left")
    btn_openlog = mkb(lh, "打开日志文件", lambda: None, small=True)
    btn_openlog.pack(side="right")
    btn_clearlog = mkb(lh, "清空", lambda: None, small=True)
    btn_clearlog.pack(side="right", padx=(0, 6))

    logbox = scrolledtext.ScrolledText(lc, height=3, font=(mono, 9), wrap="word",
                                       bg="#fbfcfe", fg=UI_TEXT, relief="flat",
                                       bd=0, highlightthickness=0,
                                       insertbackground=UI_TITLE, padx=6, pady=2)
    logbox.pack(fill="x", padx=8, pady=(0, 4))
    logbox.configure(state="disabled")
    logbox.tag_configure("ok", foreground=UI_OK)
    logbox.tag_configure("err", foreground=UI_ERR)
    logbox.tag_configure("warn", foreground=UI_WARN)
    logbox.tag_configure("dim", foreground=UI_MUTED)

    row2.pack(side="bottom", fill="x", padx=12, pady=(0, 7))
    options.pack(side="right")
    refresh_startup_label()

    # ==================== 日志 / 状态 / 线程 ====================
    def _tag_for(text):
        t = str(text)
        if "✗" in t or "❌" in t or "★ 失败" in t or "出错" in t:
            return "err"
        if "✓" in t or "✅" in t or "★ 成功" in t:
            return "ok"
        if "⚠" in t:
            return "warn"
        if t.startswith("  "):
            return "dim"
        return None

    def append(text, tag=None):
        text = str(text)
        logbox.configure(state="normal")
        logbox.insert("end", text + "\n", tag or _tag_for(text) or ())
        logbox.see("end")
        logbox.configure(state="disabled")

    def emit(text):
        msg_q.put(("log", text))


    def set_status(main, sub="", color=UI_TITLE):
        msg_q.put(("status", (main, sub, color)))

    def current_cfg():
        c = dict(cfg)
        c["account"] = var_account.get().strip()
        w = var_password.get()
        c["password_b64"] = (base64.b64encode(w.encode("utf-8")).decode("ascii")
                             if w else "")
        c["carrier"] = carrier_codes.get(var_carrier.get(), saved_code)
        c["test_url"] = var_test.get().strip() or c["test_url"]
        c["headless"] = bool(var_headless.get())
        c["wireless"] = bool(var_wireless.get())
        return c

    def set_busy(on):
        for b in LOCKABLE:
            if on:
                b.configure(state="disabled", bg=UI_DIS, fg=UI_DIS_FG)
            else:
                bg_n, fg_n = _btn_specs[b]
                b.configure(state="normal", bg=bg_n, fg=fg_n)
        # ★ v4.4：「停止」与其它按钮**反着来** —— 只有正在干活时才可点。
        try:
            if on:
                btn_stop.configure(state="normal", bg=UI_ERR, fg="#ffffff")
            else:
                btn_stop.configure(state="disabled", bg=UI_DIS, fg=UI_DIS_FG)
        except Exception:
            pass

    def worker(fn, tag=""):
        if state["busy"]:
            emit("（当前有任务在执行 —— 想中止就点左边的「停止」）")
            return
        state["busy"] = True
        state["stopping"] = False
        clear_cancel()          # ★ v4.4：上一轮的停止旗绝不能带进这一轮
        set_busy(True)

        def run():
            try:
                fn()
            except TaskCancelled:
                # ★ v4.4：用户按了「停止」——流程从检查点抛出来到这里，正常收尾。
                emit("■ 已停止：本次操作被中止（没有做完）")
                set_status("已停止", "本次操作已中止；可以重新点按钮，"
                                     "或点「关闭浏览器」清理残留窗口", UI_WARN)
                # 收尾前先把旗清掉 —— 否则 finish() 里的等待会被自己的停止旗再掐一次
                clear_cancel()
                try:
                    if state["net"] is not None:
                        state["net"].finish(why="已停止")
                except Exception as e:
                    emit("（停止收尾时出错，不影响其它操作：%s）" % e)
            except Exception as e:
                emit("✗ 出错：%s" % e)
                log("ERROR %s: %s" % (tag, e))
                set_status("出错", str(e)[:110], UI_ERR)
            finally:
                state["busy"] = False
                state["stopping"] = False
                clear_cancel()
                msg_q.put(("enable", None))

        threading.Thread(target=run, daemon=True).start()

    def on_stop():
        """★ v4.4：把当前操作整条掐掉。

        只做两件事：插旗（模块级取消事件）+ 改按钮文案，绝不硬杀线程 ——
        真正的中断发生在流程自己的"检查点"上（见 check_cancel / sleep_cancelable）。
        """
        if not state["busy"] or state["stopping"]:
            return
        state["stopping"] = True
        request_cancel()
        emit("■ 收到停止指令 —— 正在中断当前这一步…")
        set_status("正在停止…", "已发出停止指令，正在把当前这一步收尾（最多几秒）",
                   UI_WARN)
        try:
            btn_stop.configure(state="disabled")
        except Exception:
            pass

    def get_net():
        c = current_cfg()
        cfg.clear()
        cfg.update(c)          # 让后续流程都用界面上的最新值
        if state["net"] is None:
            state["net"] = CampusNet(cfg, emit)
        else:
            # 配置变了（账号/密码/无界等）就换掉会话里的引用
            state["net"].cfg = cfg
            state["net"].browser.cfg = cfg
        return state["net"]

    # ==================== 各按钮的动作 ====================
    def on_login():
        def job():
            set_status("正在登录…", "打开登录页，输入账号密码并登录，随后验证能否上网",
                       UI_WARN)
            net = get_net()
            started = time.monotonic()
            ok, sec, det = net.simple_connect()
            elapsed = time.monotonic() - started
            emit("登录流程总耗时 %.2f 秒" % elapsed)
            if ok:
                set_status("✅ 登录成功，已连接",
                           "总耗时 %.2f 秒，外网验证 %.2f 秒" % (elapsed, sec or 0.0),
                           UI_OK)
                emit("★ 成功：总耗时 %.2f 秒" % elapsed)
                net.finish(why="登录成功")
            else:
                set_status("❌ 登录失败", det, UI_ERR)
                msg_q.put(("login_error", det))
                # 失败时页面上可能正停在登录页/门户结果页 → 留给人工处置
                net.finish(keep_open=True)
        worker(job, "login")

    def on_relogin():
        def job():
            set_status("正在「注销 → 重登」…",
                       "会先注销，再回登录页输入并登录；中间会短暂断网，请稍等",
                       UI_WARN)
            net = get_net()
            ok, sec, det = net.relogin()
            if ok:
                set_status("✅ 重登成功",
                           "打开 %s 耗时 %.2f 秒 · %s"
                           % (cfg.get("test_url"), sec or 0.0, det), UI_OK)
                emit("★ 成功：%.2f 秒" % (sec or 0.0))
                net.finish(why="重登成功")
            else:
                set_status("❌ 重登失败", "%s" % det, UI_ERR)
                emit("★ 失败：%s（门户登录页已留在浏览器里，可直接手动登录）" % det)
                net.finish(keep_open=True)      # 保留窗口：上面已留真实登录页
        worker(job, "relogin")

    def on_portal():
        def job():
            url = cfg["portal_home"]
            if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
                raise ValueError("校园网门户地址无效")
            import webbrowser
            if not webbrowser.open_new_tab(url):
                raise RuntimeError("无法打开默认浏览器")
            set_status("已请求打开登录页面", "请在默认浏览器中查看校园网门户", UI_TITLE)
        worker(job, "portal")

    def on_logout():
        def job():
            net = get_net()
            set_status("正在注销…", "正在点击校园网登录页上的注销按钮", UI_WARN)
            ok = net.do_logout_portal()
            set_status("门户显示已下线" if ok else "门户注销未确认",
                       net.last_logout_note or "请尝试自服务注销", UI_OK if ok else UI_WARN)
            net.finish(keep_open=not ok, why="门户注销完成")
        worker(job, "logout")

    def on_service_logout():
        def job():
            set_status("正在注销…",
                       "会打开自服务，在「在线信息」里按本机 IP 点「注销」", UI_WARN)
            net = get_net()
            ok = net.do_logout()
            set_status("注销完成" if ok else "注销未确认",
                       "本机在线记录已从「在线信息」里消失" if ok
                       else "未能在「在线信息」里确认，请截图日志给我",
                       UI_OK if ok else UI_WARN)
            net.finish(keep_open=not ok, why="注销完成")
        worker(job, "logout")

    def on_self():
        def job():
            set_status("正在打开自服务网站…",
                       "登录后进「在线信息 / 在线设备」把残留会话强制下线", UI_WARN)
            net = get_net()
            net.open_self_service()
            set_status("自服务网站已打开", "请在浏览器里完成处置（页面不会自动关闭）",
                       UI_TITLE)
            net.finish(keep_open=True)      # 页面要留给人工，不能关
        worker(job, "self")

    def on_check():
        def job():
            set_status("正在检查…",
                       "打开门户首页读状态，并打开其它网站验证能否上网",
                       UI_WARN)
            net = get_net()
            r = net.check() or {}
            v = r.get("verdict")
            sec, det = r.get("sec"), r.get("detail") or ""
            if v == "ok":
                set_status("✅ 已连接",
                           "外网可访问%s · 门户识别为 %s"
                           % (("（%.2f 秒）" % sec) if sec else "", r.get("portal")),
                           UI_OK)
            elif v == "noconn":
                # ⑤ 用户要求：连不到其它网站就直接显示「无连接」
                set_status("❌ 无连接",
                           "打不开任何网站：%s（门户识别为 %s）"
                           % (det, r.get("portal")), UI_ERR)
            else:
                set_status("⚠ 状态未知", det, UI_WARN)
            net.finish()
        worker(job, "check")

    def on_close_browser():
        # ★ v4.4：正在干活时点它 = 先中止，再关 —— 否则关了浏览器，流程还在等它
        if state["busy"]:
            request_cancel()
        if state["net"]:
            state["net"].browser.close(shutdown=True)
            state["net"] = None
            emit("已关闭自动化浏览器")
            set_status("浏览器已关闭",
                       "自动化浏览器进程已结束（你自己开的浏览器不受影响）",
                       UI_TITLE)
        else:
            emit("（本程序还没有打开过浏览器，无需关闭）")
            set_status("浏览器未打开", "本程序还没启动过浏览器", UI_MUTED)

    def on_save():
        c = current_cfg()
        cfg.clear()
        cfg.update(c)
        save_config(cfg)
        emit("配置已保存到 %s" % CONFIG_FILE)
        set_status("配置已保存", "下次启动会从 %s 读回来" % CONFIG_FILE, UI_OK)

    def on_clearlog():
        logbox.configure(state="normal")
        logbox.delete("1.0", "end")
        logbox.configure(state="disabled")

    def on_openlog():
        opener = getattr(os, "startfile", None)
        if opener is None:
            emit("（这个系统没有 startfile，日志文件在：%s）" % LOG_FILE)
            return
        try:
            opener(LOG_FILE)
        except Exception as e:
            emit("✗ 打不开日志文件：%s（路径：%s）" % (e, LOG_FILE))

    btn_login.configure(command=on_login)
    btn_stop.configure(command=on_stop)
    btn_relogin.configure(command=on_relogin)
    btn_logout.configure(command=on_logout)
    btn_portal.configure(command=on_portal)
    btn_service_logout.configure(command=on_service_logout)
    btn_self.configure(command=on_self)
    btn_check.configure(command=on_check)
    btn_close.configure(command=on_close_browser)
    btn_save.configure(command=on_save)
    btn_clearlog.configure(command=on_clearlog)
    btn_openlog.configure(command=on_openlog)

    def poll():
        try:
            while True:
                kind, payload = msg_q.get_nowait()
                if kind == "log":
                    append(log(str(payload)))
                elif kind == "login_error":
                    from tkinter import messagebox
                    messagebox.showwarning("校园网登录失败", payload)
                elif kind == "status":
                    main, sub, color = payload
                    draw_status(main, color)
                    if sub:
                        append(sub, "dim")
                elif kind == "enable":
                    set_busy(False)
        except queue.Empty:
            pass
        root.after(120, poll)

    root.update_idletasks()
    root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())
    root.geometry("%dx%d" % (max(680, root.winfo_reqwidth()), root.winfo_reqheight()))

    append("程序已就绪。配置与日志都放在：%s" % DATA_DIR, "dim")
    append("-" * 78, "dim")
    append("【登录】            打开登录页 → 输入账号密码 → 登录 → 验证能否上网并报耗时")
    append("【注销后重登】      先注销 → 回登录页 → 输入账号密码 → 登录 → 验证上网（中途会短暂断网）")
    append("【注销】            在校园网登录页面点击注销")
    append("【打开登录页面】    在默认浏览器中打开校园网门户")
    append("【自服务注销】      打开自服务 → 登录 → 在「在线信息」里按本机 IP 注销那条记录")
    append("【打开自服务网站】  打开自服务并尽量自动登录，停在「在线信息」页，交给你手动处置")
    append("【检查状态】        读门户首页 + 打开其它网站；打不开就明确报「无连接」")
    append("【停止】            中止正在进行的操作（空闲时是灰的）—— 跑太久不想等就点它")
    append("-" * 78, "dim")
    append("收尾规则：上面几条一旦**验证成功**，会自动关掉「验证网站」那一页 ——", None)
    append("          只关本程序自己打开的那一页，绝不关浏览器、也不动你自己的标签页；", None)
    append("          失败则什么都不关（上面可能正留着登录页/自服务页）方便你手动接管。", None)
    append("          「打开自服务网站」例外 —— 那一步就是给你用的，页面一定留着。", None)
    append("-" * 78, "dim")
    append("【开机监测校园网】勾选后，由 Windows 任务计划程序在当前用户登录时启动。", None)
    append("                开机只监测 Wi-Fi，连上校园网后自动认证。每 3 秒检查一次，网卡异常时暂停计时。", None)
    append("-" * 78, "dim")
    append("开机监测 90 秒。手动切换 Wi-Fi 或关闭无线网络后结束监测。", "dim")

    poll()
    root.mainloop()


# ======================================================================
#  八、命令行入口
# ======================================================================
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--autostart" in argv:
        try:
            log("启动计时：进程创建 %s，到达主脚本 %.2fs，模块初始化 %.2fs" %
                (time.strftime("%H:%M:%S", time.localtime(_created)) if _created else "未知",
                 _entry - _created if _created else -1, time.time() - _entry))
            if hasattr(sys, "_boot_hook"):
                log("进程到运行时钩子 %.2fs，钩子到主脚本 %.2fs，初始优先级 %s" %
                    (sys._boot_hook - (_created or sys._boot_hook), _entry - sys._boot_hook,
                     getattr(sys, "_initial_priority", "?")))
        except Exception:
            pass
    cfg = load_config()

    def emit(s):
        # ★ 兜底：**打印失败绝不允许改变程序结论**。
        #   （历史上 verify() 里 emit 抛异常曾把"已连上"误判成"打不开"，
        #     见 _force_utf8_console() 里的记录。日志文件仍会记下每一行。）
        try:
            print(log(str(s)), flush=True)
        except Exception:
            try:
                log(str(s))
            except Exception:
                pass

    # 上次「注销重登」是否被中断过？如果是，本机很可能正停在断网状态。
    p = pending_info()
    if p:
        emit("=" * 58)
        emit("⚠️  上一次「注销 → 重登」是在 %s 被中断的（%s）。"
             % (p.get("at", "?"), p.get("detail", "")))
        emit("    如果现在上不了网，说明它停在了「已注销、还没登上」的中间状态。")
        emit("    直接再跑一次 --relogin（或点界面上的「注销后重登」）即可补上。")
        emit("=" * 58)

    if "--setup" in argv:
        setup_cli(cfg)
        return 0

    # ---- 开机自启动的开关与查看（纯注册表操作，不联网、不开浏览器）----
    if "--enable-startup" in argv or "--disable-startup" in argv:
        on = "--enable-startup" in argv
        ok, note = set_autostart(on)
        emit("开机自启动：%s" % note)
        if not ok:
            return 1
        st = autostart_status()
        emit("启动方式：%s，命令：%s" % (st["source"], st["command"] or "(空)"))
        return 0

    if "--startup-status" in argv:
        st = autostart_status()
        emit("开机自启动开关：%s" % ("已开启" if st["enabled"] else "未开启"))
        emit("启动方式：%s" % st["source"])
        emit("项名      ：%s" % AUTOSTART_NAME)
        emit("当前命令  ：%s" % (st["command"] or "(空)"))
        if st["enabled"]:
            emit("本程序对应：%s" % st["expected"])
            emit("是否指向本程序：%s"
                 % ("是" if st["points_here"] else
                    "否 —— 这条命令不是本程序（程序被搬走或改名了？重开一次开关即可）"))
        return 0

    # 轻量连通性探针（不开浏览器）：验证开机判定用的那两个探针是否可靠
    if "--precheck" in argv:
        probe = [cfg.get("probe_url"), cfg.get("test_url")]
        probe += list(cfg.get("test_urls") or [])
        emit("门户可达性（%s）：%s"
             % (cfg.get("portal_host"), "可达" if portal_reachable(
                 str(cfg.get("portal_host") or ""), 80, timeout=4.0) else "不可达"))
        online, why = quick_online(probe)
        emit("外网探针：%s —— %s" % ("在线" if online else "不在线", why))
        return 0 if online else 1

    if "--headless" in argv:
        cfg["headless"] = True
    if "--show" in argv:
        cfg["headless"] = False
    for a in argv:
        if a.startswith("--test-url="):
            cfg["test_url"] = a.split("=", 1)[1]

    # ---- 开机自启动实际执行的入口（Windows 开机时拉起的就是这条）----
    if "--autostart" in argv:
        # ★ 2026-12-14（用户要求「全程完全隐藏」）：无人值守**一律**无头 ——
        #   不再读 autostart_headless，也没有"失败时弹可见窗口"的例外。
        cfg["headless"] = True
        # 无人值守：收尾一律连浏览器进程一起收掉
        cfg["close_browser_on_success"] = True
        cfg["keep_browser"] = False
        net = CampusNet(cfg, emit)
        keep = False
        try:
            ok, det, keep = net.autostart(force=("--force" in argv))
            if ok is False and not getattr(net, "_boot_notified", False):
                show_boot_warning(det)
            label = "已停止或跳过" if ok is None else ("认证成功" if ok else "认证失败")
            emit("开机自启动结果：%s —— %s" % (label, det))
            return 1 if ok is False else 0
        except KeyboardInterrupt:
            emit("被中断。")
            return 1
        except Exception as e:
            emit("开机自启动出错：%s: %s" % (type(e).__name__, e))
            if cfg.get("wireless"):
                import ctypes
                ctypes.windll.user32.MessageBoxW(None, "开机连接失败，请检查无线网卡、飞行模式及 WLAN 服务。\\n" + str(e)[:140], "校园网自动登录", 48)
            return 1
        finally:
            # keep=True → 上面刚把真实登录页打开，必须留着；
            # 否则用中性说法（别在"什么都没做"的成功早退里喊"失败"）
            if net.browser.page is not None or net.browser.proc is not None:
                net.finish(keep_open=keep, why="开机自启动结束")

    if "--selftest" in argv:
        net = CampusNet(cfg, emit)
        try:
            net.selftest()
            return 0
        finally:
            net.finish()

    if "--check" in argv:
        net = CampusNet(cfg, emit)
        try:
            net.check()
            return 0
        finally:
            # 只是查状态 —— 无论结论如何都不该在屏幕上留一个浏览器
            net.finish()

    if "--logout" in argv:
        net = CampusNet(cfg, emit)
        ok = False
        try:
            ok = net.do_logout()
            note = getattr(net, "last_logout_note", "")
            emit("注销结果：%s%s" % ("成功" if ok else "未确认",
                                    ("（%s）" % note) if note else ""))
            return 0 if ok else 1
        finally:
            # 注销成功 = 目的已达，关掉窗口；未确认则留着（可能停在自服务页上）
            net.finish(keep_open=not ok, why="注销完成")

    if "--offline" in argv or "--self" in argv:
        net = CampusNet(cfg, emit)
        try:
            net.open_self_service()
            return 0
        finally:
            # 「打开自服务」这一步**就是**为了把页面交给人工处置，不能替用户关掉
            net.finish(keep_open=True)

    if "--relogin" in argv:
        # 先真点注销，再真点登录并验证（= 完整走一遍人工的两步操作）
        net = CampusNet(cfg, emit)
        ok = False
        try:
            ok, sec, det = net.relogin()
            if ok:
                emit("★ 成功：打开 %s 耗时 %.2f 秒" % (cfg.get("test_url"), sec or 0.0))
                return 0
            emit("★ 失败：%s" % det)
            return 1
        except KeyboardInterrupt:
            emit("被中断。为不让你卡在断网状态，正在把门户登录页打开…")
            return 1
        except Exception as e:
            emit("运行出错：%s: %s" % (type(e).__name__, e))
            return 1
        finally:
            # ★ 兜底：收尾时如果还没登上，就把门户登录页留在屏幕上，
            #   你手动填一下（或再跑一次）就能上网，不会一直被晾在断网里。
            try:
                if not ok:
                    p = net._page()
                    left = net.real_login_url(discover=False)
                    p.navigate(left, timeout=20)
                    emit("已把真实登录页留在浏览器里（%s）。" % left)
            except Exception:
                pass
            mark_pending(False)
            # 成功 → 自动关掉浏览器（屏幕上那页「验证站点」一并收掉）；
            # 失败 → 上面刚把真实登录页留下，必须保留窗口。
            net.finish(keep_open=not ok, why="重登成功")

    if "--connect" in argv:
        net = CampusNet(cfg, emit)
        ok = False
        try:
            ok, sec, det = net.connect(force=("--force" in argv))
            if ok:
                emit("★ 成功：打开 %s 耗时 %.2f 秒" % (cfg.get("test_url"), sec or 0.0))
            else:
                emit("★ 失败：%s" % det)
            return 0 if ok else 1
        finally:
            # 失败时 connect() 已经把自服务页打开给人工处置了 → 保留窗口
            net.finish(keep_open=not ok, why="登录成功")

    # 默认：图形界面
    run_gui(cfg)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n已中断")
        sys.exit(130)
