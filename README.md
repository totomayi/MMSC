# MMSC 物料管理系统（Windows）

一个轻量级的 Windows 桌面物料与库存管理程序，使用 Python 自带的 Tkinter 和 SQLite，无需安装数据库服务。

## 功能

- 物料档案：新增、编辑、删除；物料编码唯一。
- 库存管理：办理入库、出库，自动记录时间和备注；禁止负库存。
- 库存预警：库存达到或低于库存下限时，列表以红色显示。
- 快速查询：按编码、名称、类别和库位搜索。
- 导出清单：导出 CSV，可使用 Excel 打开。
- 数据保存在当前 Windows 用户的 `%LOCALAPPDATA%\\MMSC\\materials.db`。

## Windows 运行

1. 安装 Python 3.10 或更高版本，并在安装时勾选 **Add Python to PATH**。
2. 双击 `run.bat` 启动，或在命令行运行：

   ```bat
   python app.py
   ```

Tkinter 通常随 Windows 版 Python 一起安装。本程序不依赖第三方 Python 包。

## 打包为独立 EXE（可选）

双击 `build.bat`，脚本会创建虚拟环境、安装 PyInstaller 并打包。生成文件：`dist\\MMSC.exe`。将 EXE 复制到目标 Windows 电脑运行即可；目标电脑无需安装 Python。首次启动时，数据目录会自动创建在 `%LOCALAPPDATA%\\MMSC`。

## 备份

关闭程序后，复制 `%LOCALAPPDATA%\\MMSC\\materials.db` 到安全位置即可备份；恢复时复制回该目录。
