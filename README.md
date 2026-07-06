# pdf2md

基于 [PyMuPDF](https://pymupdf.readthedocs.io/) 的 PDF 转 Markdown 工具。支持提取文本格式（标题、粗体、斜体、代码）和嵌入图片，输出结构清晰的 Markdown 文件。

## 功能特性

- **标题识别**：根据字体大小自动识别 1~4 级标题（`#` ~ `####`）
- **文本格式**：保留粗体（`**bold**`）、斜体（`*italic*`）、粗斜体（`***bold italic***`）、行内代码（`` `code` ``）
- **图片提取**：提取 PDF 内嵌图片保存为 PNG/JPEG，在 Markdown 中以相对路径引用
- **图片定位**：根据图片在页面中的 Y 坐标，将图片与文本交错排列，还原原文档阅读顺序
- **批量转换**：一键转换整个目录下所有 PDF 文件
- **分页分隔**：不同页面之间以 `---` 水平线分隔
- **去重处理**：跨页面重复引用的图片自动去重

## 安装

### 前置要求

- Python 3.10+
- pip

### 安装依赖

```bash
pip install pymupdf
```

> 建议使用国内镜像加速：`pip install pymupdf -i https://pypi.tuna.tsinghua.edu.cn/simple`

## 使用方法

### 命令行

```bash
# 方式一：指定输入和输出目录
python pdf2md.py <输入目录> <输出目录>

# 方式二：仅指定输入目录，输出目录自动在输入目录同级生成（追加 _markdown 后缀）
python pdf2md.py <输入目录>

# 方式三：无参数，使用默认路径（需要修改脚本中的默认值）
python pdf2md.py
```

### 示例

```bash
# 转换指定目录下的所有 PDF
python pdf2md.py "F:\笔记集合\MySQL\尚硅谷MySQLmd笔记基础篇+高级篇\mysql高级篇笔记\尚硅谷官方PDF课件" "F:\笔记集合\MySQL\尚硅谷MySQLmd笔记基础篇+高级篇\mysql高级篇笔记\尚硅谷官方PDF课件_markdown"
```

### 作为 Python 模块调用

```python
from pdf2md import pdf_to_markdown, batch_convert

# 转换单个 PDF
md_path = pdf_to_markdown("input.pdf", "./output")
print(f"输出文件: {md_path}")

# 批量转换
batch_convert("./pdf_folder", "./markdown_output")
```

## 输出结构

转换后的输出目录结构如下：

```
output_dir/
├── 第01章_Linux下MySQL的安装与使用.md
├── 第02章_MySQL的数据目录.md
├── 第03章_用户与权限管理.md
├── ...
└── images/
    ├── 第01章_Linux下MySQL的安装与使用_p1_img1.png
    ├── 第01章_Linux下MySQL的安装与使用_p2_img1.png
    ├── 第02章_MySQL的数据目录_p1_img1.png
    └── ...
```

- 每个 PDF 生成一个同名的 `.md` 文件
- 所有图片统一存放在 `images/` 子目录下
- 图片命名规则：`{PDF文件名}_p{页码}_img{序号}.{扩展名}`

## Markdown 输出示例

转换后的 Markdown 文件格式示例：

```markdown
# 第04章_逻辑架构

讲师：尚硅谷-宋红康（江湖人称：康师傅）

官网：**http://www.atguigu.com**

## 1. 逻辑架构剖析

### 1.1 服务器处理客户端请求

那服务器进程对客户端进程发送的请求做了什么处理，才能产生最后的处理结果呢？

![第04章_逻辑架构_p1_img1.png](images/第04章_逻辑架构_p1_img1.png)

系统（客户端）访问`MySQL` 服务器前，做的第一件事就是建立`TCP` 连接。

**用户名或密码不对，会收到一个Access denied for user错误**

### 1.2 Connectors

---

### 2.1 MySQL 中的 SQL执行流程

`SELECT id,name FROM student WHERE gender = '女';`
```

## 工作原理

### 文本处理

1. 使用 PyMuPDF 的 `get_text("dict")` 接口获取页面中所有文本块（block）的详细信息，包括字体名称、字号、样式标志等
2. 统计页面中出现频率最高的字号作为"正文字号"（dominant size）
3. 根据字号与正文字号的比值判断标题级别：
   - ≥ 1.8x → 一级标题 `#`
   - ≥ 1.4x → 二级标题 `##`
   - ≥ 1.15x → 三级标题 `###`
   - ≥ 1.05x → 四级标题 `####`
4. 根据字体名称和 flags 标志判断文本样式（粗体/斜体/代码），合并相邻相同样式的 span 避免格式碎片化

### 图片处理

1. 使用 `page.get_images()` 获取页面中所有内嵌图片的引用信息
2. 通过 `doc.extract_image(xref)` 提取图片原始二进制数据
3. 保存为 PNG 或 JPEG 文件到 `images/` 子目录
4. 使用 `page.get_image_rects(xref)` 获取图片在页面中的位置
5. 将图片按 Y 坐标与文本块排序，还原原文档中的图文交错布局
6. 跨页面重复引用的图片通过 xref 去重，只保存一次

## 限制

- 表格不会被转换为 Markdown 表格语法，而是以纯文本形式输出
- 列表格式依赖原始 PDF 中的文本布局，可能无法完美还原
- 扫描件 PDF（纯图片无文本层）无法提取文本内容
- 非常复杂的排版（多栏、文本框环绕等）可能丢失部分布局信息

## 许可证

MIT License
