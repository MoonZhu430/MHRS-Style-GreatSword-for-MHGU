这次主要是修手感。感谢帮忙测试、提意见的朋友，大家反馈的派生问题这次都改了。

## 改了什么
- **蓄力不再“偷跑”**　以前一抬手就开始算蓄力，真蓄的剑还没举好，最高一段就已经过去了。现在和《崛起》一样，剑举到一定位置才开始蓄。普通蓄、强蓄、真蓄、激昂斩都改了，满蓄松手的时机会比 1.0 晚一点，需要重新适应一下。
- **翻滚听摇杆的了**　真・蓄力斩砍完后只能往前滚的问题修好了，摇杆推哪边就往哪边滚。
- **后退滑步更好用**　砍完再后退滑步，刚才蓄到几段会给你留着，接下来的强蓄、真蓄、激昂斩抬手后可以马上砍出去。蓄力途中后退滑步，蓄力也不会清零。
- **流斩第三段能接强蓄了**　第三段后用后退滑步，再推摇杆 + X，就是快速强蓄。以前会跳回第一段。
- **流斩翻滚后的按键改对了**　A 是横扫，X 是肩撞，推摇杆 + X 是往前冲的斩击。以前按 A 会变成肩撞。
- **补上了一些漏掉的连招**　真・蓄力斩和激昂斩砍完后可以接铁虫丝技；强蓄后的横扫可以接肩撞；空中攻击落地后可以后退滑步接强蓄；流斩连段在一丝呵成挡下攻击后、换书闪避后也多了接法。

## 怎么更新
1. 退出游戏，备份存档。
2. 删掉 `mods` 里旧的 `MHRS-Style-GreatSword` 文件夹。
3. 下载下面的 `MHRS-Style-GreatSword-v1.1.0-Relink.zip`，解压后把新文件夹放进 `mods`。

第一次安装也是这样放，然后在道具箱把风格换成「崛起风格」。请不要下载 Source code，那个不能直接安装。

MHGUXX-Relink 和 MHGURecomp、Windows 和安卓都用同一个压缩包，游戏版本 MHGU 1.4.0。1.1 目前只在 Windows 版 Relink 上试过，联机没有测试。

如果提示 `common_*.arc` 文件冲突，可以不用管。如果提示的是 `w00.arc`，或者另一个 MOD 也改大剑动作，就只能二选一。

---

## What's new
- **Charging no longer starts too early**　The charge used to count from the first frame, so a True Charged Slash could pass its best level before the sword was even up. It now starts partway through the raise, as in Sunbreak. Full charge comes a little later than in 1.0.
- **Rolls follow the stick**　After a True Charged Slash you could only roll forward. Fixed.
- **Better Silk Leap Back**　The charge level of the slash you just landed carries over to the next charge, and leaping back while charging no longer resets it.
- **Surge Slash into Strong Charge**　After the third hit, leap back, then stick + X. It used to restart the combo.
- **Surge Slash buttons after a roll**　A is the wide slash, X the tackle, stick + X the lunging slash.
- **Missing follow-ups added**　Silkbinds after True Charged Slash and Rage Slash, a tackle after the wide slash that follows a Strong Charged Slash, a strong charge after landing and leaping back, and more Surge Slash follow-ups.

**Updating**　Quit the game, back up your save, delete the old `MHRS-Style-GreatSword` folder from `mods` and put the new one in. The Source code archives cannot be installed.

One ZIP for MHGUXX-Relink and MHGURecomp, Windows and Android, MHGU 1.4.0. So far 1.1 has only been run on Relink for Windows. Multiplayer is untested.

参考 / Credits: Akumi-xu, [Rise Style Hammer](https://github.com/Akumi-xu/MHGU-Rise-Style-Hammer), [Rise-Style Long Sword](https://github.com/Akumi-xu/MHRS-Style-Long-Sword-for-MHGU-Recomp)
