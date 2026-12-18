# MOSS Layout Reverse

给 Codex 一张参考图，反推出可用于 MOSS-Image 的 Layout JSON，记录人物站位、动作、物件位置和文字排版。

## 效果对比

本例生成时额外使用了**风格 LoRA**。可以对照两张图里的五人站位、伸向镜头的手臂和顶部标题。人物表情、手势和文字细节会有变化。

| 左 · 生成图（使用风格 LoRA） | 右 · 原图 |
| :---: | :---: |
| ![生成图](examples/generated.png) | ![原图](examples/reference.png) |

## 使用方法

安装此 Skill 后，在 Codex 中附上参考图，输入：

> 用 $moss-layout-reverse 反推这张图，输出 Layout JSON。

将得到的 JSON 用于 MOSS-Image 的 Layout 工作流。默认会把插画、漫画等转为真人摄影风格，想保留原画风时直接说明即可。

<details>
<summary>查看 Codex 反推示例</summary>

![Codex 反推结果与 JSON 文件](examples/codex.png)

</details>
