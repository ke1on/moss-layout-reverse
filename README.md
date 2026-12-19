# MOSS Layout Reverse

给支持看图的 AI 一张参考图，就能反推出 MOSS-Image 的 Layout JSON，记录人物站位、动作、物件位置和文字排版。

## 优势

- **小巧**。核心指令文件 `SKILL.md` 只有约 12.7 KiB。
- **省去手动换算**。AI 估算元素边界，配套脚本校验布局并转换坐标。

## 效果对比

前两组示例的 Layout 提示词由 **Qwen4 Q6 量化版**（`Qwen4-35B-A3B-Uncensored-AD-Q6_K`）编写，出图时使用了**风格 LoRA**。

即使用能力相对有限的量化模型，也能还原多人站位和前后关系。细节仍会有偏差，例如第一组左下角的「90%」变成了「50%」，第二组的围栏倾斜角度也有变化。

<table>
  <tr>
    <th width="50%">生成图</th>
    <th width="50%">原图</th>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="examples/generated.png" width="400" alt="五人自拍生成图"></td>
    <td width="50%" valign="top"><img src="examples/reference.png" width="400" alt="五人自拍原图"></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="examples/generated2.png" width="400" alt="四人合影生成图"></td>
    <td width="50%" valign="top"><img src="examples/reference2.png" width="400" alt="四人合影原图"></td>
  </tr>
  <tr>
    <th colspan="2">漫画真人化</th>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="examples/generated3.png" width="400" alt="漫画真人化生成图"></td>
    <td width="50%" valign="top"><img src="examples/reference3.png" width="400" alt="黑白漫画原图"></td>
  </tr>
</table>

<details>
<summary>查看 AI Agent 反推第一组图片的过程与模型版本</summary>

![Qwen4 Q6 反推结果及模型版本](examples/agent.png)

</details>

## 使用方法

在支持 Skill 的 AI Agent 中安装本技能，附上参考图并输入：

> 用 $moss-layout-reverse 反推这张图，输出 Layout JSON。

将得到的 JSON 用于 MOSS-Image 的 Layout 工作流。默认会把插画、漫画等转为真人摄影风格，想保留原画风时直接说明即可。
