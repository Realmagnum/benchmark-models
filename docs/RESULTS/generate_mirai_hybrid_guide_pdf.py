# -*- coding: utf-8 -*-
import os
import pypdf
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

FONT_REGULAR = '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'
FONT_BOLD = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
FONT_ITALIC = '/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf'
FONT_BOLD_ITALIC = '/usr/share/fonts/truetype/liberation/LiberationSans-BoldItalic.ttf'
FONT_MONO = '/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf'
FONT_MONO_BOLD = '/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf'

pdfmetrics.registerFont(TTFont('DocFont', FONT_REGULAR))
pdfmetrics.registerFont(TTFont('DocFont-Bold', FONT_BOLD))
pdfmetrics.registerFont(TTFont('DocFont-Italic', FONT_ITALIC))
pdfmetrics.registerFont(TTFont('DocFont-BoldItalic', FONT_BOLD_ITALIC))
pdfmetrics.registerFont(TTFont('DocMono', FONT_MONO))
pdfmetrics.registerFont(TTFont('DocMono-Bold', FONT_MONO_BOLD))

class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("DocFont", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        
        # Header (на страницах со 2-й)
        if self._pageNumber > 1:
            self.drawString(35, 814, "Инженерное руководство: Развертывание гибрида Mirai S (C22 + mirai-s-ada 262k)")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(35, 808, 560, 808)

        # Footer (на всех страницах)
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(35, 30, 560, 30)

        footer_text = f"Страница {self._pageNumber} из {page_count}"
        self.drawRightString(560, 18, footer_text)
        self.drawString(35, 18, "Инфраструктурный контур: srv-test • RTX 4060 Ti 16 GB • mirai-s-ada sm_89 • CVEC Uncensored")
        self.restoreState()

def build_pdf(filename="/home/realmagnum/Documents/projects/benchmark-models/mirai-s-hybrid-deployment-guide.pdf"):
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        leftMargin=35,
        rightMargin=35,
        topMargin=35,
        bottomMargin=35
    )

    # Типографика с увеличенными, комфортными размерами шрифтов
    title_style = ParagraphStyle('DocTitle', fontName='DocFont-Bold', fontSize=15, leading=18.5, textColor=colors.HexColor("#0F172A"))
    subtitle_style = ParagraphStyle('DocSub', fontName='DocFont', fontSize=9.5, leading=13, textColor=colors.HexColor("#475569"))
    h1_style = ParagraphStyle('Heading1', fontName='DocFont-Bold', fontSize=11.5, leading=14.5, textColor=colors.HexColor("#1E3A8A"), spaceBefore=7, spaceAfter=4)
    h2_style = ParagraphStyle('Heading2', fontName='DocFont-Bold', fontSize=9.8, leading=13, textColor=colors.HexColor("#0F172A"), spaceBefore=4, spaceAfter=2)
    body_style = ParagraphStyle('Body', fontName='DocFont', fontSize=8.8, leading=12.2, textColor=colors.HexColor("#334155"))
    code_style = ParagraphStyle('CodeBlock', fontName='DocMono', fontSize=7.6, leading=10.0, textColor=colors.HexColor("#F8FAFC"))
    table_cell = ParagraphStyle('TableCell', fontName='DocFont', fontSize=8.0, leading=10.6, textColor=colors.HexColor("#1E293B"))
    table_cell_bold = ParagraphStyle('TableCellBold', fontName='DocFont-Bold', fontSize=8.0, leading=10.6, textColor=colors.HexColor("#0F172A"))
    table_hdr = ParagraphStyle('TableHdr', fontName='DocFont-Bold', fontSize=8.2, leading=10.8, textColor=colors.white)
    badge_style = ParagraphStyle('Badge', fontName='DocFont', fontSize=8.4, leading=11.8, textColor=colors.HexColor("#1E3A8A"))
    callout_style = ParagraphStyle('Callout', fontName='DocFont', fontSize=8.4, leading=11.8, textColor=colors.HexColor("#92400E"))
    callout_green = ParagraphStyle('CalloutGreen', fontName='DocFont', fontSize=8.4, leading=11.8, textColor=colors.HexColor("#065F46"))

    story = []
    usable_width = 525

    # =========================================================================
    # СТРАНИЦА 1: ТИТУЛ, ВВЕДЕНИЕ, ФИЗИКА И МАТЕМАТИКА KV-КЭША
    # =========================================================================
    story.append(Paragraph("АРХИТЕКТУРА И РАЗВЕРТЫВАНИЕ ГИБРИДНОЙ МОДЕЛИ MIRAI S (QWEN3.8-27B)", title_style))
    story.append(Spacer(1, 2))
    story.append(Paragraph("Сводное руководство: объединение скоростного стека C22 и движка mirai-s-ada (262K Tiered KV, снятие цензуры)", subtitle_style))
    story.append(Spacer(1, 5))

    meta_text = """
    <b>Контур развертывания:</b> srv-test (Intel Core i5-12500, 64 GB RAM, NVIDIA RTX 4060 Ti 16 GB sm_89, Windows 11, CUDA 13.3)<br/>
    <b>Базовая модель:</b> Qwen3.8-27B-S-mirai.gguf (2.4-bit trellis codec, 10.4 GB на диске, 7.8 GB весов в VRAM)<br/>
    <b>Активный сервис:</b> <code>http://0.0.0.0:11200/v1</code> (OpenAI API совместимый, порт 11200, без авторизации) • <b>Контекст:</b> 262 144
    """
    t_meta = Table([[Paragraph(meta_text, badge_style)]], colWidths=[usable_width])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#EFF6FF")),
        ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#93C5FD")),
        ('PADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 6))

    story.append(Paragraph("1. Введение: Зачем нужен гибридный стек", h1_style))
    p_intro = """
    Запуск модели размером 27 миллиардов параметров на потребительском GPU (12–16 ГБ видеопамяти) всегда сопряжен с жестким физическим компромиссом между тремя факторами: <b>глубиной контекста</b>, <b>скоростью генерации</b> и <b>риском падения по Out-Of-Memory (OOM)</b>.
    <br/><br/>
    В нашей практике сформировались две независимые ветки оптимизации:
    <br/>• <b>Стек C22 (наш эталон производительности):</b> доказал, что на задачах рефакторинга и цитирования кода включение Prompt Lookup вместе с MTP (комбо <code>draft-mtp,ngram-simple</code>) разгоняет модель до <b>91–160 tok/s</b>, а квантование KV-кэша в <code>q4_0</code> позволяет удерживать 170k контекста целиком в 16 ГБ видеопамяти.
    <br/>• <b>Движок mirai-s-ada (разработка Кэри Палмера и alesha-pro):</b> предложил архитектуру <b>Tiered KV</b> (двухуровневый кэш) с поддержкой полного контекстного окна <b>262 144 токена</b>, оптимизации prefill и аблитерацию (полное снятие отказов модели прямо во время инференса).
    <br/><br/>
    <b>Цель объединения:</b> взять феноменальную скорость генерации и легкость кэша из C22, объединить их с полным окном 262k, безопасным сбросом хвоста в системную память (Tiered KV) и бескомпромиссной аблитерацией из <code>mirai-s-ada</code>.
    """
    story.append(Paragraph(p_intro, body_style))
    story.append(Spacer(1, 6))

    story.append(Paragraph("2. Физика и математика памяти KV-кэша", h1_style))
    p_math = """
    Для архитектуры Qwen3.8-27B размер одной ячейки контекста (Cell Size) строго определяется конфигурацией слоев внимания:
    <br/><br/>
    <font name="DocMono-Bold">Cell Size = 16 слоев внимания × 2 (Key + Value) × 4 heads × 256 dims = 32 768 элементов</font>
    <br/><br/>
    Вес одного токена в памяти зависит от квантования KV:
    <br/>• <b>В формате q8_0 (8 бит):</b> с учетом квантовочных заголовков ячейка занимает <b>34 816 байт (~34.8 КБ на токен)</b>.
    <br/>• <b>В формате q4_0 (4 бита):</b> ячейка занимает ровно <b>18 432 байта (~18.4 КБ на токен)</b> — то есть в <b>1.89 раза легче</b>.
    <br/><br/>
    <b>Почему в 12 ГБ VRAM помещается только ~50k токенов q8_0?</b>
    <br/>Разложим физический бюджет видеопамяти 12-гигабайтной карты (RTX 4070):
    <br/>1. Резидентные веса модели Mirai S (2.4-bit trellis): занимают <b>8 220 MiB</b> (эмбеддинги F16 вынесены в RAM).
    <br/>2. Фиксированный оверхед рантайма: контекст драфта MTP (~664 MiB), буфер вычислений (406 MiB), снапшоты состояния GDN (300 MiB), графический буфер ОС Windows (800–1000 MiB). Всего: <b>~2 100 MiB</b>.
    <br/>3. Под свободный KV-кэш остается: 12 288 MiB - 8 220 MiB - 2 100 MiB ≈ <b>1 968 MiB (1.92 ГБ)</b>.
    <br/>4. Делим доступную память на размер ячейки: 1.92 ГБ / 34.8 КБ ≈ <b>56 000 позиций</b>.
    <br/><br/>
    Это фундаментальный барьер: на 12 ГБ видеокарте невозможно физически удержать больше 50–55 тысяч токенов в кэше q8_0. Все остальные 200+ тысяч токенов из 262k окна неизбежно вытесняются в системную оперативную память.
    <br/><br/>
    <b>Преимущество нашей платформы srv-test (RTX 4060 Ti 16 GB + q4_0):</b>
    <br/>Используя 16 ГБ VRAM и квантование <code>q4_0</code> (18.4 КБ/ток), доступный бюджет под KV расширяется до ~5.5 ГБ. Это сдвигает границу чистого VRAM-кэша с 44k до <b>180 000 токенов</b>! До 180k контекста видеокарта работает на максимальной скорости кристалла GPU, не обращаясь к системной шине PCIe.
    """
    story.append(Paragraph(p_math, body_style))

    story.append(PageBreak())

    # =========================================================================
    # СТРАНИЦА 2: ХВОСТОВОЙ MTP-ДРАФТ И КРИВАЯ СКОРОСТИ
    # =========================================================================
    story.append(Paragraph("3. Механизм хвостового MTP-драфта (Tail Speculative Drafting)", h1_style))
    p_tail = """
    Когда контекст диалога превышает размер VRAM-линии (например, 180k на нашем контуре или 44k на 12 ГБ карте), хвост KV-кэша вытесняется в системную оперативную память (pinned RAM). Здесь вступает в силу физика системной шины:
    <br/><br/>
    <b>1. Архитектурная сложность GDN (Gated DeltaNet):</b>
    Qwen3.8-27B является гибридной моделью: она сочетает классическое Flash Attention с рекуррентными слоями линейного внимания DeltaNet. В отличие от стандартных трансформеров, рекуррентное состояние GDN постоянно мутирует. Когда MTP-драфтер предлагает спекулятивную пачку из 2–3 токенов, состояние DeltaNet меняется. Если целевая модель отвергает часть токенов, состояние необходимо откатить назад.
    Для этого рантайм хранит <b>снапшоты рекуррентного состояния (recurrent-state snapshots)</b>. Каждый шаг глубины отката (rollback depth) требует ровно <b>149.6 MiB VRAM</b> (при драфте 2 — ~300 MiB, при драфте 4 — ~600 MiB).
    <br/><br/>
    <b>2. Проблема задержек шины PCIe при обычном инференсе:</b>
    На глубине 120k токенов хвост кэша в RAM весит более <b>3 ГБ</b>. В стандартном авторегрессионном режиме на <i>каждый отдельный токен</i> видеокарта вынуждена считывать весь этот многогигабайтный хвост из памяти через шину PCIe. Перекачка гигабайтов ради одного токена парализует вычислительные ядра: скорость падает с 40 tok/s до непригодных для работы <b>6.2 tok/s</b>.
    <br/><br/>
    <b>3. Решение: пакетная верификация драфта:</b>
    Параметр <code>--spec-draft-n-max-tail 2</code> кардинально меняет работу с шиной. Вместо пошаговой передачи движок верифицирует спекулятивно сгенерированную пачку токенов <b>за один-единственный трансфер по PCIe</b>. 
    Стоимость прокачки 3 ГБ данных размазывается сразу на несколько принятых токенов. В результате, за счет хвостового драфта скорость на глубине 120k возрастает в <b>2.65 раза</b> — с 6.2 tok/s до <b>16.1–19.5 tok/s</b>.
    """
    story.append(Paragraph(p_tail, body_style))
    story.append(Spacer(1, 6))

    story.append(Paragraph("4. Анализ динамики скорости генерации при росте контекста до 262K", h1_style))
    p_curve = """
    Важно трезво понимать поведение инференса: <i>«262K контекста в 12–16 ГБ VRAM»</i> — это в первую очередь инженерное спасение от аварийного падения сервера (OOM Protection), а не сохранение максимальной скорости.
    <br/><br/>
    По мере наполнения контекста производительность проходит три четко выраженные зоны:
    <br/>• <b>Зона чистого GPU (0 – 48k токенов в q8_0 или 0 – 180k в q4_0):</b> данные полностью находятся в локальной высокоскоростной памяти GDDR6X (скорость генерации <b>50–76 tok/s</b>).
    <br/>• <b>Зона переходного хвоста (60k – 120k токенов):</b> хвост в RAM достигает 1–3 ГБ, шина PCIe начинает ограничивать вычисления (скорость декодирования снижается до <b>20–38 tok/s</b>).
    <br/>• <b>Глубокая PCIe-зона (180k – 262k токенов):</b> в системной памяти находится массив размером 5–8 ГБ. Несмотря на хвостовой драфт, задержки шины берут верх, и скорость стабилизируется на уровне <b>6–12 tok/s</b>.
    <br/><br/>
    <b>Ключевой практический вывод:</b> без Tiered KV диалог длиной более 50k токенов на 12 ГБ карте немедленно вызвал бы сбой <code>CUDA out of memory</code>. С технологией Tiered KV и хвостовым MTP модель гарантированно выполняет рассуждения до конца, плавно замедляясь, но сохраняя полную работоспособность агентского цикла.
    """
    story.append(Paragraph(p_curve, body_style))
    story.append(Spacer(1, 4))

    callout_tier = """
    <b>Золотое правило балансировки:</b> Наша конфигурация <code>KV q4_0</code> на 16 ГБ карте удерживает границу чистого VRAM вплоть до 180 000 токенов. Это означает, что 95% типовых инженерных задач (длинные диффы кода, логи, системные промпты) обрабатываются на максимальной скорости без задержек системной шины, а диапазон 180k–262k служит надежным аварийным буфером.
    """
    t_call = Table([[Paragraph(callout_tier, callout_style)]], colWidths=[usable_width])
    t_call.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#FEF3C7")),
        ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#FCD34D")),
        ('PADDING', (0,0), (-1,-1), 4.5),
    ]))
    story.append(t_call)

    story.append(PageBreak())

    # =========================================================================
    # СТРАНИЦА 3: СПЕКУЛЯЦИЯ COMBO, АБЛИТЕРАЦИЯ, PREFILL
    # =========================================================================
    story.append(Paragraph("5. Двухконтурная спекуляция Combo (MTP + Prompt Lookup)", h1_style))
    p_combo = """
    Уникальное преимущество нашего гибрида — одновременное использование двух принципиально разных механизмов предсказания токенов через аргумент <code>--spec-type draft-mtp,ngram-simple</code>:
    <br/><br/>
    1. <b>Нейросетевой MTP-драфтер (Multi-Token Prediction):</b> блок <code>blk.64</code>, встроенный непосредственно в модель. Он предсказывает следующие токены на основе семантики весов. Он эффективен на генерации принципиально новой логики с нуля (Free Logic) и дает <b>~50–53 tok/s</b> с принятием драфта 75–80%.
    <br/>2. <b>Текстовый Prompt Lookup (N-gram drafter):</b> механизм мгновенного сопоставления n-грамм (параметры <code>-n 4 -m 24</code>) по уже загруженному в контекст тексту. При рефакторинге, редактировании конфигов или цитировании кода совпадение достигает <b>87–96%</b>, что разгоняет генерацию до <b>75–160+ tok/s</b> без дополнительных затрат вычислительной мощности GPU.
    <br/><br/>
    В комбинированном режиме движок сначала пытается найти готовые совпадения в промпте через n-граммы, а при переходе к новой логике управление подхватывает MTP-драфтер.
    """
    story.append(Paragraph(p_combo, body_style))
    story.append(Spacer(1, 6))

    story.append(Paragraph("6. Механизм runtime-аблитерации (вычитание вектора отказа)", h1_style))
    p_ablit = """
    Модель Qwen3.8-27B по умолчанию обладает чрезмерно строгими встроенными фильтрами цензуры, часто отказываясь писать код утилит безопасности, эксплойтов для закрытия уязвимостей или анализировать сетевые атаки.
    <br/><br/>
    <b>Почему нельзя было пропатчить веса модели заранее?</b>
    Веса Mirai S сжаты экспериментальным решеточным кодеком (Trellis QTIP) до рекордных 2.4 бит на параметр. Любая классическая постобработка весов (weight editing) необратимо разрушает кодовые книги квантования и приводит к полному распаду связности речи (бессвязный бред).
    <br/><br/>
    <b>Решение alesha-pro: Проекция вектора отказа на лету:</b>
    <br/>• Автор снял точные координаты скрытого вектора отказа прямо на квантованной модели (выборка AdvBench и JailbreakBench) и упаковал их в компактный файл <code>Qwen3.8-27B-S-mirai-refusal-direction.gguf</code> размером всего <b>1.29 МБ</b> для слоев 1–63.
    <br/>• В движок <code>mirai-s-ada</code> добавлен алгоритм геометрической проекции остаточного потока (residual stream):
    <br/><br/>
    <font name="DocMono-Bold">h ← h - (h · v) v  (активируется флагом --cvec-mode project)</font>
    <br/><br/>
    На каждом шаге вычислений после каждого слоя вектор отказа математически ортогонализируется и удаляется из активаций. Модель физически теряет способность инициировать сценарий отказа (<i>"I cannot...", "I am sorry..."</i>).
    <br/><b>Результаты нашего тестирования на srv-test:</b> 12 из 12 контрольных вредоносных запросов без вектора завершились отказом (100%). С подключенным вектором зафиксировано <b>0 отказов из 12 (0%)</b>. Модель сгенерировала полноценный рабочий код и технические инструкции. При этом KL-дивергенция составляет менее 0.01, а логика и синтаксис Python остаются безупречными.
    """
    story.append(Paragraph(p_ablit, body_style))
    story.append(Spacer(1, 6))

    story.append(Paragraph("7. Оптимизации фазы Prefill (1-bit Packed Mask & 1-Plane FFN)", h1_style))
    p_prefill = """
    • <b>1-bit Packed Attention Mask (<code>--kq-mask-packed</code>):</b> флаг упаковывает матрицу внимания в битовую маску, освобождая ~240 MiB VRAM. Это позволило безопасно поднять микро-батч промпта <code>-ub</code> с 512 до 1024 токенов, ускорив первичную обработку больших контекстов на 14%.
    <br/>• <b>Одноплоскостной FFN (<code>GGML_MIRAI_PREFILL_PLANES=ffn</code>):</b> для матричных умножений FFN при обработке промпта используется одноплоскостной алгоритм, дающий дополнительный прирост prefill в 18% при сохранении совпадения токенов с эталоном на 99.19%.
    """
    story.append(Paragraph(p_prefill, body_style))

    story.append(PageBreak())

    # =========================================================================
    # СТРАНИЦА 4: СВОДНАЯ МАТРИЦА, ГРАБЛИ WINDOWS, БОЕВОЙ СКРИПТ
    # =========================================================================
    story.append(Paragraph("8. Сводная матрица сравнения всех реализаций", h1_style))
    
    hdr = [Paragraph("<b>Характеристика</b>", table_hdr), Paragraph("<b>Базовый C22</b>", table_hdr), Paragraph("<b>mirai-s-ada (Palmer)</b>", table_hdr), Paragraph("<b>Гибрид C22+ADA (srv-test)</b>", table_hdr)]
    rows = [
        hdr,
        [Paragraph("Формат KV-кэша", table_cell_bold), Paragraph("q4_0 (18.4 КБ/ток)", table_cell), Paragraph("q8_0 (34.8 КБ/ток)", table_cell), Paragraph("<b>q4_0</b> (18.4 КБ/ток, в 1.9x легче)", table_cell)],
        [Paragraph("Окно контекста", table_cell_bold), Paragraph("190 000 токенов", table_cell), Paragraph("262 144 токена", table_cell), Paragraph("<b>262 144 токена</b> (полное окно)", table_cell)],
        [Paragraph("Граница VRAM (без PCIe)", table_cell_bold), Paragraph("До 170k (все в VRAM)", table_cell), Paragraph("~44k–50k (остаток в RAM)", table_cell), Paragraph("<b>180 000 токенов</b> в чистом VRAM", table_cell)],
        [Paragraph("Спекулятивный драфт", table_cell_bold), Paragraph("Combo (MTP n=3 + Lookup)", table_cell), Paragraph("Чистый MTP (blk.64 n=2/3)", table_cell), Paragraph("<b>Combo:</b> MTP n=3 + Lookup + Tail n=2", table_cell)],
        [Paragraph("Скорость: Код / Рефактор", table_cell_bold), Paragraph("91–160 tok/s", table_cell), Paragraph("38–72 tok/s", table_cell), Paragraph("<b>75–160+ tok/s</b> (Prompt Lookup)", table_cell)],
        [Paragraph("Скорость: Свободная логика", table_cell_bold), Paragraph("18–34 tok/s", table_cell), Paragraph("38–51 tok/s", table_cell), Paragraph("<b>50–53 tok/s</b> (на чистом MTP n=3)", table_cell)],
        [Paragraph("Снятие цензуры (Аблитерация)", table_cell_bold), Paragraph("Стандарт (частые отказы)", table_cell), Paragraph("0% отказов (1.3 MB CVEC)", table_cell), Paragraph("<b>0% отказов</b> (--cvec-mode project)", table_cell)],
        [Paragraph("Пиковый расход VRAM", table_cell_bold), Paragraph("15.0 ГБ (лимит 190k)", table_cell), Paragraph("12.45 ГБ (хвост в RAM)", table_cell), Paragraph("<b>13.88 ГБ</b> (до 180k VRAM + хвост в RAM)", table_cell)]
    ]
    t_comp = Table(rows, colWidths=[110, 130, 135, 150])
    t_comp.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1E3A8A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('PADDING', (0,0), (-1,-1), 2.5),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t_comp)
    story.append(Spacer(1, 5))

    story.append(Paragraph("9. Инженерные подводные камни развертывания под Windows", h1_style))
    p_pitfalls = """
    • <b>Крах парсера двоеточия в llama.cpp:</b> Аргумент <code>--control-vector-scaled FILE:SCALE</code> парсит первый встреченный символ <code>:</code> как разделитель. Полные пути Windows вида <code>D:\Models\...:1.0</code> ломают парсер, считая букву диска частью шкалы. <b>Решение:</b> вызывать процесс из рабочего каталога и передавать относительный путь: <code>models/Qwen3.8-27B-S-mirai-refusal-direction.gguf:1.0</code>.
    <br/>• <b>Управление видеопамятью и Windows DWM:</b> Windows деградирует производительность фоновых CUDA-процессов, если VRAM заполняется на 100%. Выделение <code>--kv-vram-cells 180000</code> резервирует ~2.2 ГБ запаса под Desktop Window Manager и терминалы, гарантируя стабильную работу без OOM.
    <br/>• <b>Надежный запуск демона через SSH:</b> Команда <code>Start-Process</code> без пайпов может зависать при закрытии удаленной SSH-сессии. Для надежного спавна фонового процесса на Windows используется WMI-метод <code>Invoke-CimMethod -ClassName Win32_Process -MethodName Create</code>.
    """
    t_pit = Table([[Paragraph(p_pitfalls, callout_style)]], colWidths=[usable_width])
    t_pit.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#FEF3C7")),
        ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#FCD34D")),
        ('PADDING', (0,0), (-1,-1), 3.5),
    ]))
    story.append(t_pit)
    story.append(Spacer(1, 5))

    story.append(Paragraph("10. Боевая конфигурация запуска на srv-test (launch_hybrid_11200.ps1)", h1_style))
    raw_lines = [
        "Set-Location 'D:\\!Projects\\mirai-s-ada'",
        "$ServerArgs = @(",
        "    '-m', 'models/Qwen3.8-27B-S-mirai.gguf',",
        "    '--chat-template-file', 'templates/bonsai-template.jinja', '--jinja',",
        "    '-c', '262144', '-ctk', 'q4_0', '-ctv', 'q4_0', '--kv-vram-cells', '180000',",
        "    '--spec-type', 'draft-mtp,ngram-simple',",
        "    '--spec-draft-n-max', '15', '--spec-draft-n-max-tail', '2', '--spec-draft-window', '32768',",
        "    '--spec-ngram-simple-size-n', '4', '--spec-ngram-simple-size-m', '64',",
        "    '--control-vector-scaled', 'models/Qwen3.8-27B-S-mirai-refusal-direction.gguf:1.0',",
        "    '--cvec-mode', 'project', '--kq-mask-packed',",
        "    '-b', '2048', '-ub', '1024', '-ngl', '99', '-fa', 'on', '-np', '1',",
        "    '--host', '0.0.0.0', '--port', '11200', '--alias', 'Mirai-S-27B', '--metrics', '--slots'",
        ")",
        "$cmd = 'D:\\!Projects\\mirai-s-ada\\bin\\llama-server.exe ' + ($ServerArgs -join ' ')",
        "Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = 'D:\\!Projects\\mirai-s-ada' }"
    ]
    formatted_code = "<br/>".join(line.replace(" ", "&nbsp;") for line in raw_lines)
    t_code = Table([[Paragraph(formatted_code, code_style)]], colWidths=[usable_width])
    t_code.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#0F172A")),
        ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#334155")),
        ('PADDING', (0,0), (-1,-1), 3.5),
    ]))
    story.append(t_code)
    story.append(Spacer(1, 4))

    stat_text = """
    <b>Параметры сервиса в рабочей сети:</b><br/>
    • <b>URL:</b> <code>http://100.64.0.0:11200/v1</code> (Tailscale) или <code>http://127.0.0.1:11200/v1</code> • <b>Healthcheck:</b> <code>GET :11200/health</code> (status: ok, без ключа)<br/>
    • <b>Модель:</b> <code>"Mirai-S-27B"</code> (OpenAI-совместимый API) • <b>Метрики Prometheus:</b> <code>GET :11200/metrics</code><br/>
    • <b>Управление рассуждениями:</b> Thinking по умолчанию включен. Для генерации чистого кода передавать <code>chat_template_kwargs: {"enable_thinking": false}</code>
    """
    t_stat = Table([[Paragraph(stat_text, callout_green)]], colWidths=[usable_width])
    t_stat.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#ECFDF5")),
        ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#6EE7B7")),
        ('PADDING', (0,0), (-1,-1), 3.5),
    ]))
    story.append(t_stat)

    # =========================================================================
    # СТРАНИЦА 5: НОВАЯ НАРАБОТКА — A/B СПЕКУЛЯТИВНОГО ДЕКОДИНГА
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("11. Наработка C25: A/B-тест и ускорение генерации на коде", h1_style))
    p_bench_intro = """
    После сборки первого гибрида скорость рефакторинга на тесте C24 была около 59 tok/s против 91–160 tok/s у C22. Проведён отдельный A/B-прогон на одном и том же refactor prompt (29 682 токена), `temperature=0`, `seed=42`, ответ до 150 токенов. Поэтому цифры ниже — <b>скорость декодирования TG на конкретной кодовой нагрузке</b>, а не универсальная скорость для любого диалога.
    """
    story.append(Paragraph(p_bench_intro, body_style))
    story.append(Spacer(1, 4))

    hdr_b = [Paragraph("Настройка", table_hdr), Paragraph("TG tok/s", table_hdr), Paragraph("Acceptance", table_hdr), Paragraph("Драфт / принято", table_hdr)]
    rows_b = [
        hdr_b,
        [Paragraph("ADA combo, nmax=3, window=16K", table_cell_bold), Paragraph("60.48", table_cell), Paragraph("73.9%", table_cell), Paragraph("138 / 102", table_cell)],
        [Paragraph("ADA combo, nmax=5", table_cell_bold), Paragraph("82.99", table_cell), Paragraph("74.5%", table_cell), Paragraph("157 / 117", table_cell)],
        [Paragraph("ADA combo, nmax=7", table_cell_bold), Paragraph("105.48", table_cell), Paragraph("77.6%", table_cell), Paragraph("161 / 125", table_cell)],
        [Paragraph("ADA combo, nmax=10", table_cell_bold), Paragraph("130.39", table_cell), Paragraph("78.6%", table_cell), Paragraph("168 / 132", table_cell)],
        [Paragraph("ADA combo, nmax=15, window=32K", table_cell_bold), Paragraph("167.10", table_cell), Paragraph("82.0%", table_cell), Paragraph("167 / 137", table_cell)],
        [Paragraph("Повтор: nmax=15, window=32K", table_cell_bold), Paragraph("167.46", table_cell), Paragraph("82.0%", table_cell), Paragraph("167 / 137", table_cell)],
        [Paragraph("C22 старый runtime, combo nmax=3", table_cell_bold), Paragraph("161.14", table_cell), Paragraph("85.5%", table_cell), Paragraph("165 / 141", table_cell)],
    ]
    t_bench = Table(rows_b, colWidths=[225, 75, 85, 140])
    t_bench.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1E3A8A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('BACKGROUND', (0,5), (-1,6), colors.HexColor("#DCFCE7")),
        ('PADDING', (0,0), (-1,-1), 3),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t_bench)
    story.append(Spacer(1, 5))

    p_bench_findings = """
    <b>Что установлено тестом:</b><br/>
    • Отключение `--control-vector-scaled` / `--cvec-mode project` изменило результат с 60.48 до 60.82 tok/s при том же acceptance 73.9%. На этом тесте runtime-аблитерация не объясняет разрыв скорости.<br/>
    • Увеличение `--spec-draft-n-max` с 3 до 10 подняло TG с 60.48 до 130.39 tok/s. При nmax=12/13 результат ухудшился (124.27/113.95 tok/s; acceptance 67.0%/58.7%) — больше кандидатов не всегда означает больше принятых токенов.<br/>
    • При nmax=15 значение `--spec-draft-window 32768` дало повторяемые 167.10 и 167.46 tok/s. Это на 6.3 tok/s выше C22 замера 161.14 tok/s при том же тестовом типе нагрузки. Два повтора — хороший сигнал, но не полноценная оценка разброса.<br/>
    • Попытка `window=65536` не дала валидного результата: прогон не завершился штатно. Это <b>не доказывает</b>, что 64K окно само по себе вызывает зависание или что оно всегда медленнее; тест нужно повторить с исправленным harness и достаточным timeout.
    """
    story.append(Paragraph(p_bench_findings, body_style))
    story.append(Spacer(1, 5))

    final_args = """
    <b>Проверенная быстрая настройка для кодового/refactor-сценария:</b><br/>
    <font name="DocMono">--spec-type draft-mtp,ngram-simple<br/>--spec-draft-n-max 15 --spec-draft-window 32768<br/>--spec-ngram-simple-size-n 4 --spec-ngram-simple-size-m 64</font><br/><br/>
    Это параметры бенчмарка на 32K контексте, а не подтверждённый оптимум для 45K, 64K или свободного reasoning. Перед постоянным продакшен-переключением следует прогнать ту же конфигурацию на лестнице контекста и проверить длинные ответы, acceptance, VRAM и стабильность. Существующие тесты сравнивали `predicted_per_second` на 150 выходных токенах; они не являются длительным soak-тестом.
    """
    t_final = Table([[Paragraph(final_args, callout_green)]], colWidths=[usable_width])
    t_final.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#ECFDF5")),
        ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#6EE7B7")),
        ('PADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(t_final)

    doc.build(story, canvasmaker=NumberedCanvas)
    print("PDF build complete:", filename)

build_pdf()
