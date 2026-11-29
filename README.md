<div align="center">
  <img src="docs/icon.png" width="96" height="96" alt="PathNote Icon" />
  <h1>PathNote · 路径备注</h1>
  <p><b>不改真实纯英文路径，在 Windows 资源管理器与“打开 / 另存为”窗口的文件名末尾直接显示中文备注</b></p>
  <p>
    <a href="https://github.com/huilygyc/PathNote/releases/latest"><img src="https://img.shields.io/badge/下载安装包-PathNote__Setup__v1.2.0.exe-2563EB?style=for-the-badge" alt="Download Setup" /></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge" alt="MIT License" /></a>
  </p>
</div>

---

## 解决什么痛点？

很多专业开发与工程工具（如深度学习训练脚本 PyTorch/OpenCV/YOLO、EDA/CAD 图纸 SolidWorks/ANSYS、Keil/STM32/Vivado 固件、UE5/Blender 资产等）**强制要求纯英文路径**，但时间一长很容易忘记 `exp_04_fp16`、`stm32_foc_v3`、`fw_prod_0319.hex` 这些英文文件夹和文件到底是干什么的。

**PathNote（路径备注）** 保持磁盘上的真实路径与文件名 **100% 原生纯英文不变**（不向你的工程目录写入任何隐藏垃圾文件），同时直接在 **Windows 10/11 资源管理器** 和任意软件弹出的 **“打开 / 另存为”文件对话框** 中，于每个文件或文件夹名字后面原位显示括号备注：

```text
📁 exp_04_fp16          (YOLOv8 论文终稿 · mAP 98.6%)     2026/11/14 21:05   文件夹
📁 stm32_foc_v3         (无刷电机闭环控制源码 · 稳定版)    2026/11/20 09:42   文件夹
📄 fw_prod_0319.hex     (量产稳定版固件 · 烧录这个!)      2026/11/24 23:30   HEX 文件
```

---

## 界面预览

### 备注库、置顶、独立配色与失效路径清理
![PathNote 主界面](docs/preview_main.png)

### 快速添加备注、独立语义选色与资源管理器实时预览
![添加备注弹窗](docs/preview_edit.png)

---

## 普通用户下载即用（无需安装 Python）

前往 [**Releases 页面**](https://github.com/huilygyc/PathNote/releases/latest) 选择任一版本：

1. **一键安装版（推荐）**：下载 **`PathNote_Setup_v1.2.0.exe`**，双击即可完成安装并自动创建桌面快捷方式与开机自启（无需管理员权限）。
2. **绿色免安装版**：下载 **`PathNote_Portable_v1.2.0_x64.zip`**，解压到任意目录双击 `PathNote.exe` 即可使用。

---

## 核心特性

- **原位行尾括号直接显示 `(备注 · 用途)`**：毫秒级坐标追踪，支持 Windows 10/11 多标签页资源管理器及各软件 `#32770`“打开/另存为”对话框，**100% 鼠标点击穿透**，不影响双击、框选与拖拽；切换到**大图标 / 超大图标视图**时自动降级为文件名下方的居中紧凑小胶囊。
- **每条备注独立语义选色（浅色/深色双适配）**：内置 6 种语义色点（经典蓝 / 稳定绿 / 警戒红 / 暖琥珀 / 暮光紫 / 岩石灰），一眼区分“量产稳定版”与“弃用旧版”，深色资源管理器自动提亮对比度。
- **`Alt + Q` 拼音首字母秒搜 + 常用目录置顶**：无需切换中文输入法，直接敲 `wsdj` 命中“无刷电机”、敲 `jlc` 命中“嘉立创”；按 `Ctrl + P` 或点 `★` 将高频项目固定在顶部，按 `Enter` 直接驱动“另存为”窗口跳进目标英文目录。
- **长备注悬停展开完整多行浮卡**：行尾保持单行清爽不遮挡；写了多行参数或详细说明的条目，鼠标在文件上停留约 0.4 秒自动弹出完整多行卡片。
- **文件改名 / 移动自动跟随 + 失效路径一键清理**：底层记录 NTFS 64 位 `FileId`，重命名或跨目录拖动自动同步路径（排除回收站）；已彻底删除的记录在管理中心自动标灰并支持安全一键清理。
- **点击直按录制快捷键 & 多文件批量拖入归类**：偏好设置中点击快捷键按钮直接按下新组合键即可生效（自动暂停全局热键防冲突）；一次框选多个文件/文件夹拖入主窗口即可批量统一分类与填备注。
- **窗口拖动 120Hz 零残影 + 待机 `0%` CPU + Z 轴右键菜单避让**：基于 `SetWinEventHook` 事件驱动，弹出右键菜单时实时挖空遮挡区域绝不穿透文字；内置手动「检查更新」直达 GitHub Releases。

---

## 默认全局快捷键（偏好设置中点击直按即可修改）

| 快捷键 | 功能说明 |
| :--- | :--- |
| **`Alt + A`** | **开启 / 关闭**文件名末尾的 `(备注 · 用途)` 显示 |
| **`Alt + S`** | 为**鼠标当前指向**或选中的英文文件/文件夹直接添加或修改备注 |
| **`Alt + Q`** | 唤起**全局快速搜索**（支持中文与拼音首字母；`Enter` 跳转目录，`Ctrl+P` 置顶，`Ctrl+C` 复制英文路径） |

---

## 开发者源码运行与打包

```powershell
git clone https://github.com/huilygyc/PathNote.git
cd PathNote
pip install -r requirements.txt
python main.py

# 一键重新生成瘦身版 PathNote_Setup_v1.2.0.exe 安装包与便携 ZIP
pip install pyinstaller pillow
.\build_release.bat
```

---

## 开源协议

基于 [MIT License](LICENSE) 开源。
