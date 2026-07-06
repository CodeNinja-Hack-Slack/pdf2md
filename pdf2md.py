import fitz
import os
import sys
import re
from pathlib import Path
from collections import Counter


BOLD_FONTS = {"Bold", "SemiBold", "Heiti", "Black", "Heavy"}
CODE_FONT_KEYS = ("Mono", "Courier", "Consolas", "Code")


def is_code_font(font_name):
    return any(k in font_name for k in CODE_FONT_KEYS)


def is_bold_font(font_name):
    return any(k in font_name for k in BOLD_FONTS)


def get_dominant_font_size(blocks):
    sizes = []
    for block in blocks:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                t = span["text"].strip()
                if t and not is_code_font(span["font"]):
                    sizes.append(round(span["size"], 1))
    if not sizes:
        return 9.8
    return Counter(sizes).most_common(1)[0][0]


def get_heading_level(size, dominant_size):
    s = round(size, 1)
    if s >= dominant_size * 1.8:
        return 1
    if s >= dominant_size * 1.4:
        return 2
    if s >= dominant_size * 1.15:
        return 3
    if s >= dominant_size * 1.05:
        return 4
    return 0


def classify_span(span):
    text = span["text"]
    if not text.strip():
        return "space"
    font = span["font"]
    flags = span["flags"]
    is_code = is_code_font(font) or bool(flags & 8)
    is_bold = bool(flags & 16) or is_bold_font(font)
    is_italic = bool(flags & 2)
    if is_code:
        return "code"
    if is_bold and is_italic:
        return "bold_italic"
    if is_bold:
        return "bold"
    if is_italic:
        return "italic"
    return "regular"


def format_group(fmt, text):
    t = text.strip()
    if not t:
        return ""
    if fmt == "code":
        return "`%s`" % t
    if fmt == "bold_italic":
        return "***%s***" % t
    if fmt == "bold":
        return "**%s**" % t
    if fmt == "italic":
        return "*%s*" % t
    return t


def merge_and_format_spans(spans):
    groups = []
    for span in spans:
        fmt = classify_span(span)
        text = span["text"]
        if groups and groups[-1][0] == fmt and fmt != "space":
            groups[-1] = (fmt, groups[-1][1] + text)
        else:
            groups.append((fmt, text))

    parts = []
    for fmt, text in groups:
        if fmt == "space":
            parts.append(" ")
        else:
            formatted = format_group(fmt, text)
            if formatted:
                parts.append(formatted)
    return "".join(parts)


def process_text_block(block, dominant_size):
    lines = block["lines"]
    block_parts = []
    heading_found = False

    all_block_spans = []
    for line in lines:
        for span in line["spans"]:
            all_block_spans.append(span)

    non_empty_spans = [s for s in all_block_spans if s["text"].strip()]
    if not non_empty_spans:
        return ""

    first_span = non_empty_spans[0]
    heading_level = get_heading_level(first_span["size"], dominant_size)

    if heading_level > 0:
        heading_text = ""
        for span in all_block_spans:
            heading_text += span["text"]
        heading_text = heading_text.strip()
        heading_text = re.sub(r"\s+", " ", heading_text)
        return "%s %s" % ("#" * heading_level, heading_text)

    paragraph_spans = []
    for line in lines:
        spans = line["spans"]
        non_empty = [s for s in spans if s["text"].strip()]
        if not non_empty:
            if paragraph_spans:
                block_parts.append(merge_and_format_spans(paragraph_spans))
                paragraph_spans = []
            continue

        first_in_line = non_empty[0]
        line_heading = get_heading_level(first_in_line["size"], dominant_size)

        if line_heading > 0:
            if paragraph_spans:
                block_parts.append(merge_and_format_spans(paragraph_spans))
                paragraph_spans = []

            heading_text = ""
            for span in spans:
                heading_text += span["text"]
            heading_text = heading_text.strip()
            heading_text = re.sub(r"\s+", " ", heading_text)
            block_parts.append("%s %s" % ("#" * line_heading, heading_text))
        else:
            paragraph_spans.extend(spans)

    if paragraph_spans:
        block_parts.append(merge_and_format_spans(paragraph_spans))

    return "\n\n".join(block_parts)


def extract_images_from_page(page, page_num, images_dir, pdf_name, seen_xrefs):
    doc = page.parent
    image_items = []
    images = page.get_images(full=True)

    for img_idx, img_info in enumerate(images):
        xref = img_info[0]
        if xref in seen_xrefs:
            continue

        try:
            base_image = doc.extract_image(xref)
        except Exception:
            continue

        if not base_image:
            continue

        image_bytes = base_image["image"]
        image_ext = base_image.get("ext", "png")

        if len(image_bytes) < 200:
            continue

        img_filename = "%s_p%d_img%d.%s" % (pdf_name, page_num + 1, img_idx + 1, image_ext)
        img_path = os.path.join(images_dir, img_filename)

        with open(img_path, "wb") as f:
            f.write(image_bytes)

        seen_xrefs[xref] = img_filename

        rects = page.get_image_rects(xref)
        y_pos = rects[0].y0 if rects else float("inf")

        image_items.append({"y_pos": y_pos, "filename": img_filename})

    for xref, img_filename in seen_xrefs.items():
        if any(item["filename"] == img_filename for item in image_items):
            continue
        try:
            rects = page.get_image_rects(xref)
        except Exception:
            continue
        for rect in rects:
            if rect.y0 >= page.rect.y0 and rect.y1 <= page.rect.y1:
                image_items.append({"y_pos": rect.y0, "filename": img_filename})

    return image_items


def page_to_markdown(page, page_num, images_dir, pdf_name, seen_xrefs):
    page_dict = page.get_text("dict")
    blocks = page_dict["blocks"]

    if not blocks:
        return ""

    dominant_size = get_dominant_font_size(blocks)
    image_items = extract_images_from_page(
        page, page_num, images_dir, pdf_name, seen_xrefs
    )

    content_items = []

    for block in blocks:
        if block["type"] == 0:
            y_pos = block["bbox"][1]
            text_md = process_text_block(block, dominant_size)
            if text_md.strip():
                content_items.append({"y_pos": y_pos, "content": text_md})

    for img in image_items:
        img_md = "![%s](images/%s)" % (img["filename"], img["filename"])
        content_items.append({"y_pos": img["y_pos"], "content": img_md})

    content_items.sort(key=lambda x: x["y_pos"])

    parts = [item["content"] for item in content_items]
    return "\n\n".join(parts)


def clean_markdown(text):
    text = re.sub(r"\*{4,}", "", text)
    text = re.sub(r"\*{3} +\*{3}", "***", text)
    text = re.sub(r"\*{2} +\*{2}", "**", text)
    text = re.sub(r"` +`", " ", text)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    text = re.sub(r"---\s*---", "---", text)
    text = text.strip()
    return text


def pdf_to_markdown(pdf_path, output_dir):
    pdf_path = Path(pdf_path)
    pdf_name = pdf_path.stem

    md_output_dir = Path(output_dir)
    md_output_dir.mkdir(parents=True, exist_ok=True)

    images_dir = md_output_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(str(pdf_path))

    all_markdown = []
    seen_xrefs = {}

    for page_num in range(len(doc)):
        page = doc[page_num]
        md = page_to_markdown(page, page_num, str(images_dir), pdf_name, seen_xrefs)
        if md.strip():
            all_markdown.append(md)

    doc.close()

    full_markdown = "\n\n---\n\n".join(all_markdown)
    full_markdown = clean_markdown(full_markdown)

    md_path = md_output_dir / ("%s.md" % pdf_name)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(full_markdown)

    return md_path


def batch_convert(input_dir, output_dir):
    input_dir = Path(input_dir)
    pdf_files = sorted(input_dir.glob("*.pdf"))

    if not pdf_files:
        print("No PDF files found in %s" % input_dir)
        return

    print("Found %d PDF files" % len(pdf_files))

    success = 0
    errors = 0

    for i, pdf_path in enumerate(pdf_files, 1):
        print("[%d/%d] Converting: %s" % (i, len(pdf_files), pdf_path.name))
        try:
            md_path = pdf_to_markdown(pdf_path, output_dir)
            print("  -> %s" % md_path)
            success += 1
        except Exception as e:
            print("  Error: %s" % e)
            import traceback
            traceback.print_exc()
            errors += 1

    print("\nDone! Success: %d, Errors: %d" % (success, errors))


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        input_dir = sys.argv[1]
        output_dir = sys.argv[2]
    elif len(sys.argv) == 2:
        input_dir = sys.argv[1]
        output_dir = str(Path(input_dir).parent / (Path(input_dir).name + "_markdown"))
    else:
        input_dir = r"F:\笔记集合\MySQL\尚硅谷MySQLmd笔记基础篇+高级篇\mysql高级篇笔记\尚硅谷官方PDF课件"
        output_dir = r"F:\笔记集合\MySQL\尚硅谷MySQLmd笔记基础篇+高级篇\mysql高级篇笔记\尚硅谷官方PDF课件_markdown"

    batch_convert(input_dir, output_dir)
