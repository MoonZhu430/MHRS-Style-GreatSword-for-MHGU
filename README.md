# 崛起风格大剑 / Rise-Style Great Sword v1.1.0-Relink

真・蓄力斩、激昂斩、流斩连段与铁虫丝技，把《怪物猎人崛起：曙光》的大剑带进 MHGU。

True Charged Slash, Rage Slash, Surge Slash Combo and Silkbind attacks: Sunbreak's Great Sword in MHGU.

## 下载 / Download

| 加载器 / Loader | 下载 / Download | 源码 / Source |
| --- | --- | --- |
| [MHGUXX-Relink](https://github.com/MHRelink/MHGUXX-Relink) 0.30.0-preview / [MHGURecomp](https://github.com/morerokk/MHGURecomp) 0.25.0 · Windows / Android | [MHRS-Style-GreatSword-v1.1.0-Relink.zip](https://github.com/MoonZhu430/MHRS-Style-GreatSword-for-MHGU/releases/download/v1.1.0-Relink/MHRS-Style-GreatSword-v1.1.0-Relink.zip) | [构建说明 / Build notes](docs/BUILD.md) |

[发布页 / Releases](https://github.com/MoonZhu430/MHRS-Style-GreatSword-for-MHGU/releases) · MHGU 1.4.0

GitHub 自动生成的 Source code 压缩包仅供开发使用，不能直接安装。文件名带 Relink，但同一个压缩包也适用于 MHGURecomp。

GitHub's Source code archives are for developers and cannot be installed. The same ZIP also works on MHGURecomp despite its name.

## 中文

### 内容

- **连段**　蓄力斩、强蓄力斩、真・蓄力斩、横扫、上捞、肩撞，蓄力中可以转向。空中可以蓄力斩和突刺。
- **红蓝书**　两套替换技，任务中可以迅速切换。

| 位置 | 可选招式 |
| --- | --- |
| 肩撞类型 | 冲撞攻击 / 防御冲撞 |
| 蓄力类型 | 真・蓄力斩 / 激昂斩 |
| 基本连段 | 蓄力斩连段 / 流斩连段 |
| 铁虫丝技 ZL+X | 金刚蓄力斩 / 一丝呵成架势 / 狩猎锋刃 |
| 铁虫丝技 ZL+A | 强化纳刀 / 后退滑步 |

- **翔虫**　三只翔虫、疾翔（上方、前方、瞄准方向）、悬停和翔虫受身。
- **表现**　动作、判定和动作值取自《崛起：曙光》，配有音效、手柄震动、蓄力光效和铁虫丝特效。
- **大剑设置**　集中 Lv1–3、翔虫使 Lv1–3、按键提示开关。

### 1.1 更新了什么

- **蓄力不再“偷跑”**　以前一抬手就开始算蓄力，真蓄的剑还没举好，最高一段就已经过去了。现在和《崛起》一样，剑举到一定位置才开始蓄。普通蓄、强蓄、真蓄、激昂斩都改了，满蓄松手的时机会比 1.0 晚一点，需要重新适应一下。
- **翻滚听摇杆的了**　真・蓄力斩砍完后只能往前滚的问题修好了，摇杆推哪边就往哪边滚。
- **后退滑步更好用**　砍完再后退滑步，刚才蓄到几段会给你留着，接下来的强蓄、真蓄、激昂斩抬手后可以马上砍出去。蓄力途中后退滑步，蓄力也不会清零。
- **流斩第三段能接强蓄了**　第三段后用后退滑步，再推摇杆 + X，就是快速强蓄。以前会跳回第一段。
- **流斩翻滚后的按键改对了**　A 是横扫，X 是肩撞，推摇杆 + X 是往前冲的斩击。以前按 A 会变成肩撞。
- **补上了一些漏掉的连招**　真・蓄力斩和激昂斩砍完后可以接铁虫丝技；强蓄后的横扫可以接肩撞；空中攻击落地后可以后退滑步接强蓄；流斩连段在一丝呵成挡下攻击后、换书闪避后也多了接法。

### 安装与更新

1. 退出游戏，备份存档（Windows 版 Relink 在 `%APPDATA%\MHGUXX-Relink\save\`）。移走本 MOD 的旧版和其他修改大剑动作的 MOD。
2. 解压，把 `MHRS-Style-GreatSword` 文件夹放进游戏的 `mods`。正确路径是 `mods\MHRS-Style-GreatSword\romfs\...`。不需要安装其他武器 MOD。
3. 装备大剑，在道具箱「更改风格・狩技」选择「崛起风格」。按 A 编辑替换技，L/R 换书，X 进入大剑设置。
4. 卸载时先换回原版风格并存档，再退出游戏，移走本文件夹。

### 操作（Switch 按键）

| 操作 | 效果 |
| --- | --- |
| 按住 X，松开挥出 | 蓄力斩；挥完再按住 X 接强蓄力斩 |
| 强蓄力斩后推摇杆 + X | 真・蓄力斩或激昂斩 |
| A / X+A | 横扫 / 上捞 |
| 蓄力中 A | 肩撞 |
| 拔刀时 ZL+X / ZL+A | 铁虫丝技 |
| 收刀时 ZL+X / ZL+A / ZL+ZR | 疾翔：上方 / 前方 / 准星方向 |
| ZL+X+A | 迅速切换红蓝书 |
| 被击飞时 ZL+B | 翔虫受身 |
| 空中按住 X / 按 ZR | 空中蓄力斩 / 空中突刺 |

选中替换技时，左侧会显示招式说明和按键。

### 提示“冲突”怎么办

和部分 MOD 同装时，MOD 管理界面可能显示本 MOD 有**文件冲突**。这通常只表示两个 MOD 带有同名文件，**不代表不能一起用**，实测可以正常运行。

- **可以忽略**　提示的是 `common_*.arc`，例如与崛起风格太刀、崛起风格盾斧同装。这几个 MOD 改的菜单内容相同。
- **需要二选一**　另一个 MOD 也修改大剑动作，或提示的是 `w00.arc`。
- 如果提示冲突并且游戏里确实不正常，请先只保留本 MOD 测试，再逐个加回其他 MOD。

### 兼容与验证范围

- **与原作的差异**　没有墙面跑和疾翔落地后的侧向滑行。猎人喊声用 GU 自带的。装备、怪物和伤害结算沿用 GU。空中蓄力速度、流斩第三段后的强蓄速度、准星高度、部分光效大小和音量为自定值。选择崛起风格时隐藏狩技栏。
- **兼容性**　可能与其他修改 w00、大剑动作或风格菜单的 MOD 冲突。风格列表最多 8 行，占满时「崛起风格」会占用炼金风格的位置，仅对大剑生效。
- **已验证**　Windows 和安卓端均可正常运行，Windows 使用 Relink 0.30.0-preview 与 Recomp 0.25.0。Windows 版 Relink 上与 mhgu-sdk、GU Training、Frontier Weapons、崛起风格太刀 v1.40.0、崛起风格盾斧同装运行。以上为 1.0 的测试结果，1.1 目前只在 Windows 版 Relink 上试过。
- **未验证**　联机，以及上述以外的加载器版本。

### 参考与致谢

本项目参考了 [Akumi-xu](https://github.com/Akumi-xu) 的两个项目，在此感谢。

- **[崛起风格大锤 v0.8.9](https://github.com/Akumi-xu/MHGU-Rise-Style-Hammer)**（主要底板）　插件接管武器动作、动作库扩展、判定与动作值写入、霸体、红蓝书菜单、翔虫槽、疾翔、翔虫受身、按键提示、音效制作和武器握持。
- **[崛起风格太刀 v1.40.0](https://github.com/Akumi-xu/MHRS-Style-Long-Sword-for-MHGU-Recomp)**　与 GU 原生动作的衔接、空中飞行、铁虫丝线条、收拔刀时的武器位置、手柄震动波形和界面布局。

大剑的动作、派生、判定表和铁虫丝技按《崛起：曙光》的大剑数据另外制作。

## English

### Contents

- **Moves**　Charged, Strong Charged and True Charged Slash, wide and rising slashes, tackles, aerial charged slash and thrust. Turn while charging.
- **Switch Skills**　Two scrolls with Switch Skill Swap: Tackle / Guard Tackle, True Charged Slash / Rage Slash, Charged / Surge Slash Combo, Adamant Charged Slash / Strongarm Stance / Hunting Edge, Power Sheathe / Silk Leap Back.
- **Wirebugs**　Three Wirebugs, Wiredash (up, forward, aimed), hanging and Wirefall.
- **Presentation**　Motions, hit timing and motion values from Sunbreak, with sound, rumble, charge glow and silk effects.
- **Settings**　Focus Lv1–3, Wirebug Whisperer Lv1–3 and button hints.

### What's new in 1.1

- **Charging no longer starts too early**　The charge used to count from the first frame, so a True Charged Slash could pass its best level before the sword was even up. It now starts partway through the raise, as in Sunbreak. Full charge comes a little later than in 1.0.
- **Rolls follow the stick**　After a True Charged Slash you could only roll forward. Fixed.
- **Better Silk Leap Back**　The charge level of the slash you just landed carries over to the next charge, and leaping back while charging no longer resets it.
- **Surge Slash into Strong Charge**　After the third hit, leap back, then stick + X. It used to restart the combo.
- **Surge Slash buttons after a roll**　A is the wide slash, X the tackle, stick + X the lunging slash.
- **Missing follow-ups added**　Silkbinds after True Charged Slash and Rage Slash, a tackle after the wide slash that follows a Strong Charged Slash, a strong charge after landing and leaping back, and more Surge Slash follow-ups.

### Installation and updates

1. Quit the game and back up your save (`%APPDATA%\MHGUXX-Relink\save\` for Relink on Windows). Remove older copies of this mod and other Great Sword movesets.
2. Extract the ZIP and put the `MHRS-Style-GreatSword` folder into `mods`, giving `mods\MHRS-Style-GreatSword\romfs\...`. No other weapon mod is required.
3. Equip a Great Sword and select Rise Style under Change Style/Arts at the Item Box. Press A to edit Switch Skills, L/R to change scrolls and X for settings.
4. To uninstall, return to a stock style, save, quit and remove the folder.

### Controls (Switch buttons)

| Input | Move |
| --- | --- |
| Hold and release X | Charged Slash; hold X again for the Strong Charged Slash |
| Stick + X after a Strong Charged Slash | True Charged Slash or Rage Slash |
| A / X+A | Wide Slash / Rising Slash |
| A while charging | Tackle |
| ZL+X / ZL+A, weapon drawn | Silkbind attacks |
| ZL+X / ZL+A / ZL+ZR, weapon sheathed | Wiredash up / forward / aimed |
| ZL+X+A | Switch Skill Swap |
| ZL+B when knocked away | Wirefall |
| Hold X / press ZR in the air | Aerial charged slash / thrust |

### If a conflict is shown

The mod manager may report **file conflicts** between this mod and some others. This usually only means that both contain a file with the same name. **It does not mean they cannot be used together**, and they ran correctly in our tests.

- **Safe to ignore**　`common_*.arc`, for example with Rise-Style Long Sword or Rise-Style Charge Blade. These mods contain the same menu edit.
- **Choose one**　Another mod that changes Great Sword motions, or a conflict on `w00.arc`.
- If a conflict is shown and something is wrong in the game, test with this mod alone, then add the others back one at a time.

### Compatibility and test coverage

- **Differences**　No wall running or sideways landing slides. Hunter voices, equipment, monsters and damage resolution are GU's. Aerial charge speed, the charge speed after the third Surge Slash, reticle height and some effect sizes and volumes are our own values. Hunter Arts are hidden while Rise Style is selected.
- **Compatibility**　Other edits to w00, Great Sword motions or the style menu may conflict. The style list holds 8 rows. When it is full, Rise Style takes the Alchemy row for the Great Sword only.
- **Tested**　Runs on Windows and Android, with Relink 0.30.0-preview and Recomp 0.25.0 used on Windows. On Relink for Windows it also ran alongside mhgu-sdk, GU Training, Frontier Weapons, Rise-Style Long Sword v1.40.0 and Rise-Style Charge Blade. These results are from 1.0; 1.1 has so far only been run on Relink for Windows.
- **Untested**　Multiplayer and loader versions other than those above.

### Credits

This project builds on two projects by [Akumi-xu](https://github.com/Akumi-xu).

- **[Rise Style Hammer v0.8.9](https://github.com/Akumi-xu/MHGU-Rise-Style-Hammer)** (main base)　Motion takeover, motion bank extension, hits, armor, scroll menu, Wirebug gauge, Wiredash, Wirefall, button hints, audio and weapon grip.
- **[Rise-Style Long Sword v1.40.0](https://github.com/Akumi-xu/MHRS-Style-Long-Sword-for-MHGU-Recomp)**　Links to GU's native actions, flight, silk lines, weapon position when sheathing, rumble waveforms and HUD layout.

## 许可说明 / Licensing

本项目的原创内容未设置项目许可证。第三方材料保留各自的版权与许可声明，见 [NOTICE.md](NOTICE.md)。非官方爱好者作品，免费分享。

No project license is specified for the original work. Third-party terms and copyright notices still apply, see [NOTICE.md](NOTICE.md). Unofficial fan work, shared free of charge.
