"""
Модуль генерации PDF отчётов для врача
"""

import os
from datetime import datetime
from typing import List, Dict, Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
)
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# Пытаемся зарегистрировать кириллический шрифт
FONT_NAME = "Helvetica"
FONT_BOLD = "Helvetica-Bold"

def _init_cyrillic_font():
    """Инициализация шрифта с поддержкой кириллицы.

    Приоритет:
    1. Путь из переменной окружения PDF_FONT_PATH
    2. Распространённые пути DejaVu / Arial в Linux/macOS
    3. Фоллбек на стандартный Helvetica (может не поддерживать кириллицу)
    """
    global FONT_NAME, FONT_BOLD

    candidates = []

    env_font = os.environ.get("PDF_FONT_PATH")
    if env_font:
        candidates.append((env_font, None))

    # Windows
    candidates.append(
        (
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        )
    )

    # Linux (наш Docker)
    candidates.append(
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        )
    )

    # Возможные пути на macOS
    candidates.append(
        (
            "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
            None,
        )
    )
    candidates.append(
        (
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        )
    )

    for regular_path, bold_path in candidates:
        try:
            if not os.path.exists(regular_path):
                continue

            pdfmetrics.registerFont(TTFont("CustomCyrillic", regular_path))
            FONT_NAME = "CustomCyrillic"

            if bold_path and os.path.exists(bold_path):
                pdfmetrics.registerFont(TTFont("CustomCyrillic-Bold", bold_path))
                FONT_BOLD = "CustomCyrillic-Bold"
            else:
                FONT_BOLD = FONT_NAME

            return
        except Exception:
            continue


_init_cyrillic_font()


def generate_pdf_report(
    pet: Dict,
    records: List[Dict],
    reminders: List[Dict],
    pet_photo_path: Optional[str] = None,
) -> str:
    """
    Генерация PDF отчёта для врача
    
    Args:
        pet: данные питомца
        records: список записей
        reminders: список напоминаний
    
    Returns:
        путь к созданному PDF файлу
    """
    
    # Создаём временный файл
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"/tmp/pet_report_{pet['id']}_{timestamp}.pdf"
    
    # Настраиваем документ
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        rightMargin=20*mm,
        leftMargin=20*mm,
        topMargin=20*mm,
        bottomMargin=20*mm
    )
    
    # Создаём стили
    styles = getSampleStyleSheet()
    
    # Кастомные стили
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Title'],
        fontName=FONT_BOLD,
        fontSize=18,
        spaceAfter=10*mm,
        textColor=HexColor('#2C3E50')
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontName=FONT_BOLD,
        fontSize=14,
        spaceBefore=8*mm,
        spaceAfter=4*mm,
        textColor=HexColor('#34495E')
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontName=FONT_NAME,
        fontSize=10,
        leading=14
    )
    
    small_style = ParagraphStyle(
        'CustomSmall',
        parent=styles['Normal'],
        fontName=FONT_NAME,
        fontSize=9,
        textColor=HexColor('#7F8C8D')
    )
    
    # Собираем контент
    story = []
    
    # === Заголовок ===
    story.append(Paragraph(
        f"История здоровья: {pet['name']}", 
        title_style
    ))

    # Фото питомца (если есть)
    if pet_photo_path and os.path.exists(pet_photo_path):
        try:
            img = Image(pet_photo_path, width=40 * mm, height=40 * mm)
            img.hAlign = "RIGHT"
            story.append(img)
            story.append(Spacer(1, 5 * mm))
        except Exception:
            # Если по какой-то причине изображение не вставилось — просто пропускаем
            pass
    
    # Информация о питомце
    pet_type = pet.get("type", "")
    story.append(Paragraph(
        f"Тип: {pet_type}",
        normal_style
    ))

    # Дополнительные данные из анкеты
    details_lines = []

    gender_map = {"м": "мальчик", "ж": "девочка"}
    gender_raw = pet.get("gender")
    if gender_raw:
        details_lines.append(f"Пол: {gender_map.get(gender_raw, gender_raw)}")

    if pet.get("breed"):
        details_lines.append(f"Порода: {pet['breed']}")

    if pet.get("birth_date"):
        details_lines.append(f"Дата рождения: {pet['birth_date']}")

    if pet.get("weight") is not None:
        details_lines.append(f"Вес: {pet['weight']} кг")

    if pet.get("vaccinations"):
        details_lines.append(f"Вакцинация: {pet['vaccinations']}")

    if pet.get("owner_name"):
        details_lines.append(f"Владелец: {pet['owner_name']}")

    if details_lines:
        story.append(Paragraph(
            "<br/>".join(details_lines),
            normal_style
        ))

    report_date = datetime.now().strftime("%d.%m.%Y")
    story.append(Paragraph(
        f"Дата отчёта: {report_date}",
        small_style
    ))
    
    story.append(Spacer(1, 10*mm))
    
    # === Визиты к врачу ===
    visits = [r for r in records if r.get('is_visit')]
    if visits:
        story.append(Paragraph("Визиты к врачу", heading_style))

        visits_no_photo = [v for v in visits[:20] if not v.get('photo_path')]
        visits_with_photo = [v for v in visits[:20] if v.get('photo_path')]

        if visits_no_photo:
            visit_data = [["Дата", "Описание", "Тег"]]
            for visit in visits_no_photo:
                date = format_date(visit['created_at'])
                text = truncate_text(visit.get('text') or visit.get('description') or '-', 50)
                tag = visit.get('tag') or '-'
                visit_data.append([date, text, tag])
            visit_table = create_table(visit_data)
            story.append(visit_table)
            story.append(Spacer(1, 3*mm))

        for visit in visits_with_photo:
            date = format_date(visit['created_at'])
            text = visit.get('text') or visit.get('description') or '-'
            tag = visit.get('tag') or ''
            tag_label = f"  [{tag}]" if tag else ""
            story.append(Paragraph(f"<b>{date}</b>  —  {text}{tag_label}", normal_style))
            photo_path = visit['photo_path']
            if os.path.exists(photo_path):
                try:
                    img = Image(photo_path, width=60*mm, height=60*mm)
                    img.hAlign = "LEFT"
                    story.append(img)
                except Exception:
                    story.append(Paragraph("<i>[фото не удалось вставить]</i>", small_style))
            story.append(Spacer(1, 4*mm))

        story.append(Spacer(1, 5*mm))
    
    # === Записи (по категориям) ===
    story.append(Paragraph("Записи", heading_style))
    
    # Группируем по тегам
    tagged_records = {}
    untagged_records = []
    
    for record in records:
        if record.get('tag'):
            tag = record['tag']
            if tag not in tagged_records:
                tagged_records[tag] = []
            tagged_records[tag].append(record)
        else:
            untagged_records.append(record)
    
    # Выводим по категориям
    for tag, tag_records in sorted(tagged_records.items()):
        story.append(Paragraph(f"<b>{tag.capitalize()}</b>", normal_style))
        _add_records_with_photos(story, tag_records[:15], normal_style, small_style)
        story.append(Spacer(1, 3*mm))

    # Остальные записи
    if untagged_records:
        story.append(Paragraph("<b>Прочие записи</b>", normal_style))
        _add_records_with_photos(story, untagged_records[:20], normal_style, small_style)
    
    story.append(Spacer(1, 8*mm))
    
    # === Напоминания и лекарства ===
    if reminders:
        story.append(Paragraph("История напоминаний", heading_style))
        
        reminder_data = [["Дата", "Напоминание", "Статус"]]
        for reminder in reminders[:20]:
            date = format_date(reminder['created_at'])
            text = truncate_text(reminder['text'], 45)
            status = reminder['status']
            reminder_data.append([date, text, status])
        
        reminder_table = create_table(reminder_data, col_widths=[30*mm, 95*mm, 30*mm])
        story.append(reminder_table)
    
    # === Подвал ===
    story.append(Spacer(1, 15*mm))
    story.append(Paragraph(
        "Отчёт сгенерирован автоматически",
        small_style
    ))
    
    # Собираем документ
    doc.build(story)
    
    return filename


def _add_records_with_photos(story, records_list, normal_style, small_style):
    """Вывод записей: таблица для текстовых + фото под записями, у которых есть изображение."""
    records_no_photo = [r for r in records_list if not r.get('photo_path')]
    records_with_photo = [r for r in records_list if r.get('photo_path')]

    # Записи без фото — компактная таблица
    if records_no_photo:
        record_data = [["Дата", "Запись"]]
        for record in records_no_photo:
            date = format_date(record['created_at'])
            text = truncate_text(record.get('text') or '-', 60)
            record_data.append([date, text])
        record_table = create_table(record_data, col_widths=[35*mm, 120*mm])
        story.append(record_table)
        story.append(Spacer(1, 3*mm))

    # Записи с фото — каждая отдельным блоком
    for record in records_with_photo:
        date = format_date(record['created_at'])
        text = record.get('text') or '-'
        story.append(Paragraph(f"<b>{date}</b>  —  {text}", normal_style))
        photo_path = record['photo_path']
        if os.path.exists(photo_path):
            try:
                img = Image(photo_path, width=60*mm, height=60*mm)
                img.hAlign = "LEFT"
                story.append(img)
            except Exception:
                story.append(Paragraph("<i>[фото не удалось вставить]</i>", small_style))
        story.append(Spacer(1, 4*mm))


def format_date(date_str: str) -> str:
    """Форматирование даты"""
    try:
        dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        return dt.strftime("%d.%m.%Y")
    except:
        return date_str[:10] if len(date_str) >= 10 else date_str


def truncate_text(text: str, max_length: int) -> str:
    """Обрезка текста с многоточием"""
    if len(text) <= max_length:
        return text
    return text[:max_length-3] + "..."


def generate_family_pdf_report(
    family_name: str,
    pets_data: List[Dict],
) -> str:
    """
    Генерация семейного PDF отчёта.

    Args:
        family_name: название семьи
        pets_data: список словарей [{pet, records, reminders, photo_path}, ...]

    Returns:
        путь к PDF файлу
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"/tmp/family_report_{timestamp}.pdf"

    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "FamilyTitle",
        parent=styles["Title"],
        fontName=FONT_BOLD,
        fontSize=20,
        spaceAfter=10 * mm,
        textColor=HexColor("#2C3E50"),
    )

    heading_style = ParagraphStyle(
        "FamilyHeading",
        parent=styles["Heading2"],
        fontName=FONT_BOLD,
        fontSize=14,
        spaceBefore=8 * mm,
        spaceAfter=4 * mm,
        textColor=HexColor("#34495E"),
    )

    pet_title_style = ParagraphStyle(
        "FamilyPetTitle",
        parent=styles["Heading1"],
        fontName=FONT_BOLD,
        fontSize=16,
        spaceBefore=4 * mm,
        spaceAfter=6 * mm,
        textColor=HexColor("#2980B9"),
    )

    normal_style = ParagraphStyle(
        "FamilyNormal",
        parent=styles["Normal"],
        fontName=FONT_NAME,
        fontSize=10,
        leading=14,
    )

    small_style = ParagraphStyle(
        "FamilySmall",
        parent=styles["Normal"],
        fontName=FONT_NAME,
        fontSize=9,
        textColor=HexColor("#7F8C8D"),
    )

    story = []

    story.append(Paragraph(f"Семейный отчёт: {family_name}", title_style))
    report_date = datetime.now().strftime("%d.%m.%Y")
    story.append(Paragraph(f"Дата отчёта: {report_date}", small_style))
    story.append(Spacer(1, 10 * mm))

    for idx, pd in enumerate(pets_data):
        if idx > 0:
            story.append(PageBreak())

        pet = pd["pet"]
        records = pd.get("records", [])
        reminders = pd.get("reminders", [])
        photo_path = pd.get("photo_path")

        story.append(Paragraph(f"{pet['name']} ({pet.get('type', '')})", pet_title_style))

        if photo_path and os.path.exists(photo_path):
            try:
                img = Image(photo_path, width=35 * mm, height=35 * mm)
                img.hAlign = "RIGHT"
                story.append(img)
                story.append(Spacer(1, 3 * mm))
            except Exception:
                pass

        details = []
        gender_map = {"м": "мальчик", "ж": "девочка"}
        if pet.get("gender"):
            details.append(f"Пол: {gender_map.get(pet['gender'], pet['gender'])}")
        if pet.get("breed"):
            details.append(f"Порода: {pet['breed']}")
        if pet.get("birth_date"):
            details.append(f"Дата рождения: {pet['birth_date']}")
        if pet.get("weight") is not None:
            details.append(f"Вес: {pet['weight']} кг")
        if pet.get("owner_name"):
            details.append(f"Владелец: {pet['owner_name']}")
        if details:
            story.append(Paragraph("<br/>".join(details), normal_style))
            story.append(Spacer(1, 5 * mm))

        # Записи
        if records:
            story.append(Paragraph("Записи", heading_style))
            record_data = [["Дата", "Запись", "Тег"]]
            for r in records[:30]:
                date = format_date(r["created_at"])
                text = truncate_text(r.get("text") or r.get("description") or "-", 50)
                tag = r.get("tag") or "-"
                record_data.append([date, text, tag])
            story.append(create_table(record_data))
            story.append(Spacer(1, 5 * mm))

        # Напоминания
        if reminders:
            story.append(Paragraph("Напоминания", heading_style))
            rem_data = [["Дата", "Напоминание", "Статус"]]
            for r in reminders[:20]:
                date = format_date(r["created_at"])
                text = truncate_text(r["text"], 45)
                status = r["status"]
                rem_data.append([date, text, status])
            story.append(create_table(rem_data, col_widths=[30 * mm, 95 * mm, 30 * mm]))

    # Подвал
    story.append(Spacer(1, 15 * mm))
    story.append(Paragraph("Семейный отчёт сгенерирован автоматически", small_style))

    doc.build(story)
    return filename


def create_table(data: List[List[str]], col_widths: List = None) -> Table:
    """Создание стилизованной таблицы"""
    
    if col_widths is None:
        col_widths = [35*mm, 85*mm, 35*mm]
    
    table = Table(data, colWidths=col_widths)
    
    style = TableStyle([
        # Заголовок
        ('BACKGROUND', (0, 0), (-1, 0), HexColor('#3498DB')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), FONT_BOLD),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        
        # Тело таблицы
        ('FONTNAME', (0, 1), (-1, -1), FONT_NAME),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        
        # Чередующиеся строки
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, HexColor('#ECF0F1')]),
        
        # Границы
        ('GRID', (0, 0), (-1, -1), 0.5, HexColor('#BDC3C7')),
        
        # Выравнивание
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ])
    
    table.setStyle(style)
    return table
