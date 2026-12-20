# 乐动4K（ydsd）

复刻《乐动时代》的 Godot 4.7.2 **4 轨下落式音游**（Android / PC 通用），工程名 `乐动4K`，包名 `com.zzzzzz1233.ydsd`。

## 玩法与特性

- **原版 4 轨视觉**：沿用原始工程贴图与轨道算法 —— 4 轨 × 3 条竖向色带（黑 85%/白 72%/黑 85%，占轨宽 25%，顶宽 0.24 渐扩）；5 色黑胶+火焰音符随机（爆气切换金色）；原版 `pad_idle/pad_press` 判定盘按轨道色调制；无歌曲背景时回退原始雪山 `game_bg.jpg`
- **歌曲背景**：每首歌两张背景（`bg.jpg` 基础 / `bg_fever.jpg` 爆气）在游戏内真实渲染，爆气时交叉淡入
- **居中判定字**：全屏只有一个 PERFECT / GREAT / GOOD / MISS，居中原地弹出刷新，不再按轨道分裂；轨道只做闪光/光晕/火焰
- **完整判定**：PERFECT / GREAT / GOOD / MISS，连击、准确率（MAX%）、SS/S/A/B/C 评级、历史最佳成绩
- **倍率与爆气**：COMBO! 10 / 25 / 40 连击 → X2 / X3 / X4 倍率；≥40 连击进入 FEVER（音符变金、火焰全开、背景切换为爆气版）
- **4 帧程序化火焰**：每次打击在对应判定盘喷出 4 帧火焰动画 + 光晕
- **多指输入**：独立指针表，支持 3 指 / 4 指同时按下；滑轨换轨（带滞回阈值）会触发新轨道的点击判定；Hold 长条归属按下的手指，其他手指在同轨点按/抬起不会误断
- **Hold 规则**：按住到尾完整结算；提前松手、滑出轨道、暂停期间抬手都会断连并记 MISS；上滑可提前收尾（不加连击）
- **曲库**：`new-my_type/manifest.json` 索引，71 首曲目 / 159 张谱面；每个 osz 只保留 4K(CS≈4) 谱面，按难度从易到难排序最多保留 5 个；背景取 `[Events]` 声明的背景图（回退文件名/尺寸启发式），16:9 裁剪 1280×720，并派生爆气版 `bg_fever.jpg`
- **厚重科技风界面**：`tools/gen_tech_ui.py` 程序化生成拉丝金属九宫格面板/按钮/卡片/滑块、倒角厚描边、铆钉、琥珀橙+青蓝配色、金属立体 Logo 与涡轮「4K」背景；首页/曲库/难度/闯关/宠物/设置/暂停/结算全部换装
- **免登录直进**：首页 → 曲库 / 闯关（36 关，逐关解锁）/ 宠物（团子·小白猫、月牙·月亮兔，自绘装饰）/ 设置
- **暂停与结算**：暂停可调下落速度、判定延迟、命中震动；结算显示评级、FULL COMBO、各判定计数，可再来一次 / 更换难度 / 返回曲库
- **无商城、无对战、无卡通人物**

## 目录结构

```
project.godot / export_presets.cfg   Godot 工程配置、Android 导出预设
Main.tscn / main.gd                  入口
menu_controller.gd                   首页 / 曲库 / 难度 / 闯关 / 宠物 / 设置 六个页面
game.gd / Game.tscn                  游戏主逻辑（下落、判定、输入、HUD、暂停、结算）
game_config.gd                       Autoload：设置与进度存档（user://progress.cfg）
diff_card.gd / DiffCard.tscn         难度选择卡片
Note.tscn / note.gd                  音符节点
assets/                              程序化生成的美术与字体（notes / pads / fx / ui / pets / fonts / backgrounds）
new-my_type/                         曲库：manifest.json + 每首歌的 audio.ogg、bg.jpg、bg_fever.jpg、难度 json
tools/convert_osz.py                 .osz → new-my_type 格式 批量转换器
tools/gen_assets.py                  程序化美术生成脚本（火焰 4 帧/宠物/图标等）
tools/gen_tech_ui.py                 厚重科技风 UI 贴图（面板/按钮/卡片/背景/Logo）
assets/orig/                         原始工程沿用贴图：notes(6 色)/pads(2 张)/backgrounds(game_bg.jpg)
```

## 曲库格式（`new-my_type/`）

```
manifest.json
<folder>/audio.ogg        统一转码 libvorbis -q:a 3
<folder>/bg.jpg           1280×720 基础背景
<folder>/bg_fever.jpg     爆气背景（提亮 + 高饱和 + 金色光晕）
<folder>/<Diff>.json      单个难度谱面：bpm / notes [{t, lane, hold, end_t}] / duration
```

## 工具脚本

```bash
# 1) 批量转换 osz 压缩包（默认读 ../新建文件夹，输出到 new-my_type）
python3 tools/convert_osz.py --src /path/to/osz_dir --out new-my_type
# 2) 重新生成全部程序化美术（4 帧火焰 / 宠物 / 图标）
python3 tools/gen_assets.py
# 3) 重新生成厚重科技风 UI 贴图（面板 / 按钮 / 卡片 / 背景 / Logo）
python3 tools/gen_tech_ui.py
```

依赖：Python 3 + Pillow + ffmpeg。

## 运行

```bash
godot --path . --editor            # 编辑器
godot --path .                     # 直接运行
```

调试参数（`--` 之后）：`--play=<曲目索引>:<难度索引>` 直接开谱，`--page=songs|diff|stage|pet|settings` 直达页面，
`--auto` 自动打谱，`--shot=<png>` / `--shot-at=<秒>` 截图，`--input-test` 运行输入逻辑自测（三指/四指、滑轨、Hold 断连）。

## 构建 Android APK

需要 Godot 4.7.2 导出模板、JDK 17、Android SDK（build-tools 35 / platform android-35）与 debug keystore。

```bash
godot --headless --path . --import
godot --headless --path . --export-debug "Android" ../build/out/ydsd-debug.apk
```

## 已知说明

- 仅在 Linux 桌面（Xvfb + 软件 OpenGL）下做过自动化截图与输入逻辑自测，真机触控与震动需在 Android 手机上实测。
- `AscensiO - IllusiO Lament of the Unredeemed` 源谱 10160 音符 / 509 秒，未做过滤。
