import os
import datetime
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from PIL import Image, ImageDraw, ImageFont

def render_code_to_image(source_path, output_image_path, max_lines=45):
    """Genera una imagen PNG del código fuente de un script para simular una captura."""
    if not os.path.exists(source_path):
        print(f"[!] Archivo {source_path} no encontrado para captura.")
        return
        
    with open(source_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()[:max_lines]
    
    width = 950
    height = len(lines) * 22 + 40
    
    img = Image.new("RGB", (width, height), color="#f4f7f4")
    draw = ImageDraw.Draw(img)
    
    try:
        font = ImageFont.truetype("/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf", 13)
    except IOError:
        font = ImageFont.load_default()
        
    y = 20
    for idx, line in enumerate(lines, 1):
        line_str = f"{idx:3d} | {line.rstrip()}"
        draw.text((15, y), f"{idx:3d} | ", font=font, fill="#888888")
        draw.text((70, y), line.rstrip(), font=font, fill="#132a13")
        y += 22
        
    os.makedirs(os.path.dirname(output_image_path), exist_ok=True)
    img.save(output_image_path)
    print(f"[+] Captura de código generada: {output_image_path}")

def set_cell_background(cell, hex_color):
    """Establece el color de fondo de una celda de tabla en Word."""
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)

def set_table_apa7_borders(table):
    """Aplica bordes estilo APA 7 (solo borde superior de la tabla y borde inferior de la tabla, sin líneas verticales ni horizontales internas)."""
    tblPr = table._tbl.tblPr
    tblBorders = parse_xml(
        '<w:tblBorders %s>'
        '  <w:top w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
        '  <w:bottom w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
        '  <w:left w:val="none"/>'
        '  <w:right w:val="none"/>'
        '  <w:insideH w:val="none"/>'
        '  <w:insideV w:val="none"/>'
        '</w:tblBorders>' % nsdecls('w')
    )
    tblPr.append(tblBorders)

def set_cell_bottom_border(cell, hex_color="000000", sz="8"):
    """Establece un borde inferior en una celda específica (para el encabezado)."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{hex_color}"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(tcBorders)

def add_heading_styled(doc, text, level):
    """Agrega un encabezado estilizado según la paleta de colores del proyecto."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    
    run = p.add_run(text)
    run.font.name = "Arial"
    run.bold = True
    
    if level == 1:
        run.font.size = Pt(18)
        run.font.color.rgb = RGBColor(19, 42, 19) # Verde Oscuro (#132a13)
    elif level == 2:
        run.font.size = Pt(14)
        run.font.color.rgb = RGBColor(43, 122, 67) # Verde Terracota (#2b7a43)
    else:
        run.font.size = Pt(12)
        run.font.color.rgb = RGBColor(85, 107, 47) # Verde Oliva (#556b2f)
        
    return p

def add_code_block(doc, text):
    """Agrega un bloque de código estilizado tipo terminal con un borde izquierdo verde."""
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.2)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:left w:val="single" w:sz="24" w:space="8" w:color="2b7a43"/></w:pBdr>')
    pPr.append(pBdr)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="f4f7f4"/>')
    pPr.append(shd)
    
    run = p.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(19, 42, 19)
    return p

def add_paragraph_normal(doc, text, bold_prefix=None, space_after=10, italic=False):
    """Agrega un párrafo de texto normal en Arial de 11pt."""
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(space_after)
    
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.bold = True
        r_pre.font.name = "Arial"
        r_pre.font.size = Pt(11)
        r_pre.font.color.rgb = RGBColor(51, 51, 51)
        
    run = p.add_run(text)
    run.font.name = "Arial"
    run.font.size = Pt(11)
    run.italic = italic
    run.font.color.rgb = RGBColor(51, 51, 51)
    return p

def add_apa7_rules_table(doc, num_table, title_table, data):
    """Agrega una tabla estilo APA 7 con 2 columnas (Regla y Relación)."""
    p_num = doc.add_paragraph()
    p_num.paragraph_format.space_before = Pt(8)
    p_num.paragraph_format.space_after = Pt(2)
    p_num.paragraph_format.keep_with_next = True
    run_num = p_num.add_run(f"Tabla {num_table}")
    run_num.bold = True
    run_num.font.name = "Arial"
    run_num.font.size = Pt(10)
    run_num.font.color.rgb = RGBColor(0, 0, 0)
    
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(6)
    p_title.paragraph_format.keep_with_next = True
    run_title = p_title.add_run(title_table)
    run_title.italic = True
    run_title.font.name = "Arial"
    run_title.font.size = Pt(10)
    run_title.font.color.rgb = RGBColor(51, 51, 51)

    table = doc.add_table(rows=len(data) + 1, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_apa7_borders(table)
    
    table.columns[0].width = Inches(2.3)
    table.columns[1].width = Inches(4.2)
    
    headers = ["Regla de Negocio", "Relación con la Consulta"]
    for col_idx, h_text in enumerate(headers):
        cell = table.rows[0].cells[col_idx]
        cell.text = h_text
        run = cell.paragraphs[0].runs[0]
        run.font.name = "Arial"
        run.font.size = Pt(10)
        run.bold = True
        run.font.color.rgb = RGBColor(0, 0, 0)
        set_cell_bottom_border(cell)
        
    for row_idx, (rn, relation) in enumerate(data, 1):
        row = table.rows[row_idx]
        
        cell_rn = row.cells[0]
        cell_rn.text = rn
        run_rn = cell_rn.paragraphs[0].runs[0]
        run_rn.font.name = "Arial"
        run_rn.font.size = Pt(9.5)
        run_rn.bold = True
        run_rn.font.color.rgb = RGBColor(0, 0, 0)
        
        cell_rel = row.cells[1]
        cell_rel.text = relation
        run_rel = cell_rel.paragraphs[0].runs[0]
        run_rel.font.name = "Arial"
        run_rel.font.size = Pt(9.5)
        run_rel.font.color.rgb = RGBColor(51, 51, 51)
        
    doc.add_paragraph()

def add_apa7_summary_table(doc, num_table, title_table, data):
    """Agrega una tabla estilo APA 7 con 3 columnas para el resumen final."""
    p_num = doc.add_paragraph()
    p_num.paragraph_format.space_before = Pt(8)
    p_num.paragraph_format.space_after = Pt(2)
    p_num.paragraph_format.keep_with_next = True
    run_num = p_num.add_run(f"Tabla {num_table}")
    run_num.bold = True
    run_num.font.name = "Arial"
    run_num.font.size = Pt(10)
    run_num.font.color.rgb = RGBColor(0, 0, 0)
    
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(6)
    p_title.paragraph_format.keep_with_next = True
    run_title = p_title.add_run(title_table)
    run_title.italic = True
    run_title.font.name = "Arial"
    run_title.font.size = Pt(10)
    run_title.font.color.rgb = RGBColor(51, 51, 51)

    table = doc.add_table(rows=len(data) + 1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_apa7_borders(table)
    
    table.columns[0].width = Inches(1.0)
    table.columns[1].width = Inches(3.7)
    table.columns[2].width = Inches(1.8)
    
    headers = ["Regla", "Descripción", "Módulo(s) que la implementan"]
    for col_idx, h_text in enumerate(headers):
        cell = table.rows[0].cells[col_idx]
        cell.text = h_text
        run = cell.paragraphs[0].runs[0]
        run.font.name = "Arial"
        run.font.size = Pt(10)
        run.bold = True
        run.font.color.rgb = RGBColor(0, 0, 0)
        set_cell_bottom_border(cell)
        
    for row_idx, (rn, desc, modules) in enumerate(data, 1):
        row = table.rows[row_idx]
        
        cell_rn = row.cells[0]
        cell_rn.text = rn
        run_rn = cell_rn.paragraphs[0].runs[0]
        run_rn.font.name = "Arial"
        run_rn.font.size = Pt(9.5)
        run_rn.bold = True
        
        cell_desc = row.cells[1]
        cell_desc.text = desc
        run_desc = cell_desc.paragraphs[0].runs[0]
        run_desc.font.name = "Arial"
        run_desc.font.size = Pt(9.5)
        
        cell_mod = row.cells[2]
        cell_mod.text = modules
        run_mod = cell_mod.paragraphs[0].runs[0]
        run_mod.font.name = "Arial"
        run_mod.font.size = Pt(9.5)
        
    doc.add_paragraph()

def add_screenshot_image(doc, filename, caption):
    """Inserta una captura de pantalla centrada con su pie de foto en cursiva."""
    filepath = f"assets/screenshots/{filename}"
    if os.path.exists(filepath):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(8)
        p_img.paragraph_format.space_after = Pt(4)
        p_img.add_run().add_picture(filepath, width=Inches(5.8))
        
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_after = Pt(12)
        run_cap = p_cap.add_run(caption)
        run_cap.font.name = "Arial"
        run_cap.font.size = Pt(9.5)
        run_cap.italic = True
        run_cap.font.color.rgb = RGBColor(85, 85, 85)

def create_project_document():
    # Generar capturas de los scripts antes de compilar
    print("[*] Generando capturas de pantalla de código de los scripts...")
    render_code_to_image("importador.py", "assets/screenshots/code_importador.png", max_lines=45)
    render_code_to_image("interfaz.py", "assets/screenshots/code_interfaz.png", max_lines=45)
    render_code_to_image("limpiar_base_datos.py", "assets/screenshots/code_limpiar_base_datos.png", max_lines=40)

    doc = Document()
    
    # Configurar márgenes estándar
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)
        
    # --- PORTADA ---
    for _ in range(3):
        doc.add_paragraph()
        
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_title = p_title.add_run("REPORTE TÉCNICO DE IMPLEMENTACIÓN Y ANÁLISIS DE NEGOCIO")
    run_title.font.name = "Arial"
    run_title.font.size = Pt(24)
    run_title.bold = True
    run_title.font.color.rgb = RGBColor(19, 42, 19)
    
    p_subtitle = doc.add_paragraph()
    p_subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_sub = p_subtitle.add_run("Base de Datos MySQL 'tiendaPanDulce' y Dashboard de Administración & POS")
    run_sub.font.name = "Arial"
    run_sub.font.size = Pt(14)
    run_sub.font.color.rgb = RGBColor(43, 122, 67)
    
    for _ in range(6):
        doc.add_paragraph()
        
    p_meta = doc.add_paragraph()
    p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_runs = [
        ("Curso: ", True), ("Bases de Datos II - BD3\n", False),
        ("Estudiante/Autor: ", True), ("Sergio David Percy Monge Muñoz\n", False),
        ("Fecha de Sincronización: ", True), (f"{datetime.date.today().strftime('%d/%m/%Y')}\n", False),
        ("Entorno Operativo: ", True), ("MySQL Server 8.0 & Python CustomTkinter GUI", False)
    ]
    for text_val, is_bold in meta_runs:
        run = p_meta.add_run(text_val)
        run.font.name = "Arial"
        run.font.size = Pt(11)
        run.bold = is_bold
        run.font.color.rgb = RGBColor(51, 51, 51)
        
    doc.add_page_break()
    
    # --- ANÁLISIS DE SCRIPTS ---
    add_heading_styled(doc, "1. Análisis de Scripts y Lógica Funcional", level=1)
    
    # importador.py
    add_heading_styled(doc, "1.1. Script de Importación Masiva (importador.py)", level=2)
    add_paragraph_normal(doc, 
        "Este script implementa el proceso ETL (Extracción, Transformación y Carga) de tiendaPanDulce. Su flujo abarca desde la carga de variables de entorno "
        "desde un archivo `.env`, la conexión inicial a MySQL para crear la base de datos física, la verificación y creación del esquema relacional jerárquico de 10 tablas "
        "mediante SQLAlchemy ORM, la limpieza de registros previos mediante truncado ordenado, y finalmente el procesamiento de los registros transaccionales "
        "del archivo 'datostiendas.csv' utilizando optimizaciones en memoria con Pandas y carga en lotes (Bulk Insert en chunks)."
    )
    add_screenshot_image(doc, "code_importador.png", "Captura 1.1: Fragmento inicial del script importador.py que define los modelos relacionales con SQLAlchemy.")
        
    # interfaz.py
    add_heading_styled(doc, "1.2. Interfaz Gráfica y Dashboard (interfaz.py)", level=2)
    add_paragraph_normal(doc, 
        "La interfaz del sistema está construida en Python utilizando CustomTkinter (interfaz moderna y responsiva con soporte para temas claros y oscuros). "
        "Se comunica con la base de datos mediante SQLAlchemy SessionMaker, garantizando una conexión segura y transaccional. La interfaz se estructura en pestañas "
        "que responden a las necesidades comerciales: Dashboard, Caja POS, Gestión de Inventario, Consultas Avanzadas y Reportes de Co-ocurrencias."
    )
    add_screenshot_image(doc, "code_interfaz.png", "Captura 1.2: Fragmento inicial del script interfaz.py encargado de configurar la GUI y la conexión a MySQL.")

    # limpiar_base_datos.py
    add_heading_styled(doc, "1.3. Script de Mantenimiento (limpiar_base_datos.py)", level=2)
    add_paragraph_normal(doc, 
        "Este pequeño script de control permite purgar rápidamente la base de datos de datos operacionales de prueba (como transacciones temporales de caja, "
        "detalles de venta y registros de pago) sin borrar los catálogos estandarizados en español (como categorías y métodos de pago). Aplica un desactivado "
        "temporal de la validación de claves foráneas (`FOREIGN_KEY_CHECKS = 0`) para ejecutar truncates eficientes."
    )
    add_screenshot_image(doc, "code_limpiar_base_datos.png", "Captura 1.3: Código completo de limpiar_base_datos.py para mantenimiento.")

    doc.add_page_break()

    # --- SECCIONES DE LA INTERFAZ, CONSULTAS Y REGLAS (UNIFICADO - NO REDUNDANTE) ---
    add_heading_styled(doc, "2. Secciones de la Interfaz, Consultas y Reglas de Negocio", level=1)
    
    add_paragraph_normal(doc, 
        "Este apartado unifica la explicación de la finalidad de cada sección de la interfaz gráfica con su respectiva captura de pantalla "
        "y el análisis completo de las consultas SQL, reglas de negocio e implicancias lógicas de las bases de datos asociadas a cada módulo, eliminando redundancias.",
        space_after=15
    )
    
    # 2.1 Dashboard
    add_heading_styled(doc, "2.1. Módulo Dashboard — Resumen de Negocio", level=2)
    add_paragraph_normal(doc, 
        "Finalidad: Muestra un consolidado en tiempo real del dinero facturado histórico, la cantidad de ventas cerradas y la cantidad de productos en estado crítico de stock (<= 20 unidades). Además, incluye una lista dinámica con alertas rojas que detallan qué SKU específico requiere reposición inmediata en góndola."
    )
    add_screenshot_image(doc, "vista_dashboard.png", "Captura 2.1: Vista del Dashboard mostrando ingresos, conteo de ventas y alertas dinámicas de stock bajo.")
    
    add_paragraph_normal(doc, "Este módulo ejecuta el método `actualizar_dashboard()` (líneas 363–404 de la interfaz original).", italic=True)
    
    add_heading_styled(doc, "Consulta 1.1: Ingresos Totales", level=3)
    add_code_block(doc, "SELECT SUM(monto_pago) FROM pago")
    add_paragraph_normal(doc, "Línea del código: 368", bold_prefix="• ")
    add_paragraph_normal(doc, "RN14 (información histórica de transacciones).", bold_prefix="• Reglas de negocio: ")
    add_paragraph_normal(doc, "Monto pagado en cada transacción. Se suma para obtener el ingreso total acumulado histórico.", bold_prefix="• Columnas consultadas: ")
    
    add_heading_styled(doc, "Consulta 1.2: Conteo de Ventas", level=3)
    add_code_block(doc, "SELECT COUNT(*) FROM venta")
    add_paragraph_normal(doc, "Línea del código: 370", bold_prefix="• ")
    add_paragraph_normal(doc, "RN14 (información histórica de transacciones).", bold_prefix="• Reglas de negocio: ")
    add_paragraph_normal(doc, "Cuenta el número total de transacciones registradas en la tabla `venta`, proporcionando una métrica de volumen de negocio.", bold_prefix="• Columnas consultadas: ")
    
    add_heading_styled(doc, "Consulta 1.3: Alerta de Stock Bajo (en memoria)", level=3)
    add_code_block(doc, "stock_bajo_count = sum(1 for p in self.productos_db if p[\"stock\"] <= 20)")
    add_paragraph_normal(doc, "Línea del código: 372", bold_prefix="• ")
    add_paragraph_normal(doc, "RN05 (gestión de inventario), RN11 (verificación de stock < 20 unidades).", bold_prefix="• Reglas de negocio: ")
    add_paragraph_normal(doc, "Mide la columna `p.stock` (cargada previamente desde la base de datos). Se evalúa contra el umbral crítico de 20 unidades en memoria para detectar productos que requieren reposición inmediata.", bold_prefix="• Columnas consultadas: ")
    
    add_heading_styled(doc, "Consulta de Carga Inicial: Productos con Categoría", level=3)
    add_code_block(doc, 
        "SELECT p.id_producto, p.sku, p.nombre, p.descripcion,\n"
        "       p.precio_unitario, p.stock, c.nombre as categoria\n"
        "FROM producto p\n"
        "JOIN categoria c ON p.id_categoria = c.id_categoria\n"
        "ORDER BY p.nombre"
    )
    add_paragraph_normal(doc, "Líneas de código: 141–147", bold_prefix="• ")
    add_paragraph_normal(doc, "RN06 (clasificación obligatoria), RN07 (SKU único del producto).", bold_prefix="• Reglas de negocio: ")
    
    p_cols = doc.add_paragraph()
    p_cols.paragraph_format.line_spacing = 1.15
    p_cols.paragraph_format.left_indent = Inches(0.2)
    p_cols.add_run("• Columnas consultadas y por qué:\n").bold = True
    p_cols_data = [
        ("p.id_producto: ", "identificador único interno utilizado para asociar artículos al carrito de cobros."),
        ("p.sku: ", "código de barras o SKU único (RN07) que identifica de manera unívoca cada producto comercializado."),
        ("p.nombre: ", "nombre legible de cara al cliente para mostrar en la interfaz."),
        ("p.descripcion: ", "detalle ampliado del producto (marca y tipo)."),
        ("p.precio_unitario: ", "precio vigente para calcular los montos unitarios y subtotales en el POS."),
        ("p.stock: ", "nivel físico de existencias decimales en tiempo real para verificar disponibilidad (RN05)."),
        ("c.nombre: ", "nombre de la categoría para agrupar e identificar el rubro al que pertenece (RN06).")
    ]
    for lbl, desc in p_cols_data:
        r_lbl = p_cols.add_run(f"  - {lbl}")
        r_lbl.bold = True
        r_desc = p_cols.add_run(f"{desc}\n")
        
    doc.add_page_break()
    
    # 2.2 Caja POS
    add_heading_styled(doc, "2.2. Módulo Caja & Cobros — Terminal POS", level=2)
    add_paragraph_normal(doc, 
        "Finalidad: Terminal activa de ventas. Permite filtrar productos de forma instantánea mediante un buscador, seleccionar clientes registrados o crear nuevos a través de un modal flotante rápido, y simular el pago seleccionando Efectivo, Yape, PLIN o Tarjeta. Al finalizar, genera un ticket digital del cobro y deduce el stock."
    )
    add_screenshot_image(doc, "vista_caja.png", "Captura 2.2: Panel de Caja registrando una venta con la lista de catálogo de clientes y de métodos de pago.")
    
    add_paragraph_normal(doc, "Este módulo es implementado en el archivo `interfaz.py` dentro del método `registrar_venta_db()` (líneas 657–754).", italic=True)
    
    # Catálogos del POS
    add_heading_styled(doc, "Consulta 4.1: Catálogo de Clientes (Carga POS)", level=3)
    add_code_block(doc, "SELECT id_cliente, nombre, apellido, telefono FROM cliente ORDER BY nombre, apellido")
    add_paragraph_normal(doc, "Línea del código: 150", bold_prefix="• ")
    add_paragraph_normal(doc, "RN09 (asociación opcional de clientes), RN10 (identificación única).", bold_prefix="• Reglas de negocio: ")
    add_paragraph_normal(doc, "id_cliente (PK para la venta), nombre y apellido (visualización en combo) y telefono (contacto opcional).", bold_prefix="• Columnas consultadas: ")
    
    add_heading_styled(doc, "Consulta 4.2: Catálogo de Tipos de Pago (Carga POS)", level=3)
    add_code_block(doc, "SELECT id_tipo_pago, nombre FROM tipo_pago ORDER BY nombre")
    add_paragraph_normal(doc, "Línea del código: 154", bold_prefix="• ")
    add_paragraph_normal(doc, "RN08 (método de pago obligatorio por venta).", bold_prefix="• Reglas de negocio: ")
    add_paragraph_normal(doc, "id_tipo_pago (identificador FK) y nombre (vías de cobro: Efectivo, Yape, PLIN, Tarjeta).", bold_prefix="• Columnas consultadas: ")
    
    # Operación de Venta
    add_heading_styled(doc, "Consulta 5.1: Verificación de Stock previo", level=3)
    add_code_block(doc, "SELECT stock, nombre FROM producto WHERE id_producto = :id")
    add_paragraph_normal(doc, "Línea del código: 663", bold_prefix="• ")
    add_paragraph_normal(doc, "RN04 (control de stock por venta).", bold_prefix="• Reglas de negocio: ")
    add_paragraph_normal(doc, "stock (para validar existencias suficientes en caja antes del cobro) y nombre (para mostrar un warning en caso de que no alcance).", bold_prefix="• Columnas consultadas: ")
    
    add_heading_styled(doc, "Consultas 5.2–5.5: Bloque de Inserción Transaccional", level=3)
    add_code_block(doc, 
        "-- 1. Registrar cabecera de venta (Línea 679)\n"
        "INSERT INTO venta (id_venta, fecha, hora, id_cliente) VALUES (:id, :f, :h, :c);\n\n"
        "-- 2. Registrar cobro en pagos (Línea 683)\n"
        "INSERT INTO pago (id_pago, monto_pago) VALUES (:id, :m);\n\n"
        "-- 3. Conectar venta, pago y método (Línea 687)\n"
        "INSERT INTO metodo_pago (id_venta, id_pago, id_transferencia, id_tipo_pago) VALUES (:v, :p, :t, :tp);\n\n"
        "-- 4. Insertar cada producto en el detalle (Línea 697)\n"
        "INSERT INTO detalle_venta (id_venta, id_producto, cantidad, precio_unitario_venta) VALUES (:v, :p, :c, :pu);\n\n"
        "-- 5. Descontar stock correspondiente en float (Línea 704)\n"
        "UPDATE producto SET stock = stock - :qty WHERE id_producto = :id;"
    )
    
    p_trans = doc.add_paragraph()
    p_trans.paragraph_format.line_spacing = 1.15
    p_trans.add_run("Reglas de negocio implementadas en la transacción:\n").bold = True
    trans_data = [
        ("RN03: ", "el insert en detalle_venta asocia de manera obligatoria cada artículo vendido a la boleta principal."),
        ("RN04: ", "se descuenta del stock mediante UPDATE (UPDATE producto SET stock = stock - qty) en formato flotante."),
        ("RN08: ", "vincula la venta a un método de pago y tipo de pago en la tabla metodo_pago."),
        ("RN09: ", "el id_cliente en la tabla venta permite valores NULL (venta a cliente no registrado)."),
        ("RN13: ", "precio_unitario_venta almacena el valor al momento de la venta, garantizando que permanezca inalterable ante posteriores cambios de precio en el catálogo.")
    ]
    for lbl, desc in trans_data:
        r_lbl = p_trans.add_run(f"  - {lbl}")
        r_lbl.bold = True
        p_trans.add_run(f"{desc}\n")

    doc.add_page_break()
    
    # 2.3 Inventario
    add_heading_styled(doc, "2.3. Módulo Gestión de Inventario", level=2)
    add_paragraph_normal(doc, 
        "Finalidad: Panel de administración física de productos. Cuenta con un buscador por nombre o SKU. La tabla incluye ahora la columna de Unidad de Medida (U.M.) y el Stock Existente en formato float. Permite seleccionar un producto de la lista para editar rápidamente su precio y stock desde campos de entrada inferiores, o eliminarlo permanentemente."
    )
    add_screenshot_image(doc, "vista_inventario.png", "Captura 2.3: Tabla de Gestión de Inventario integrando la unidad de medida y stock decimal.")
    
    doc.add_page_break()

    # 2.4 Consultas Avanzadas
    add_heading_styled(doc, "2.4. Módulo Consultas Avanzadas — 5 Criterios de Análisis", level=2)
    add_paragraph_normal(doc, 
        "Este módulo (método `actualizar_vista_consultas()`, líneas 1417–1610) consolida la información transaccional "
        "y física de la base de datos de acuerdo con los 5 criterios analíticos de negocio requeridos para Pan Dulce."
    )
    
    # Criterio 1
    add_heading_styled(doc, "Criterio 1: Registro de Ventas Diarias", level=3)
    add_code_block(doc,
        "SELECT\n"
        "    v.fecha AS Fecha,\n"
        "    COUNT(DISTINCT v.id_venta) AS `Num Ventas`,\n"
        "    COALESCE(dv_sum.total_qty, 0) AS `Unidades Vendidas`,\n"
        "    SUM(p.monto_pago) AS `Total Facturado`\n"
        "FROM venta v\n"
        "JOIN metodo_pago mp ON v.id_venta = mp.id_venta\n"
        "JOIN pago p ON mp.id_pago = p.id_pago\n"
        "LEFT JOIN (\n"
        "    SELECT v2.fecha, SUM(dv.cantidad) AS total_qty\n"
        "    FROM detalle_venta dv\n"
        "    JOIN venta v2 ON dv.id_venta = v2.id_venta\n"
        "    GROUP BY v2.fecha\n"
        ") dv_sum ON v.fecha = dv_sum.fecha\n"
        "GROUP BY v.fecha\n"
        "ORDER BY v.fecha DESC"
    )
    
    crit1_rules = [
        ("RN03 — Asociación obligatoria de productos a una venta", "La subquery dv_sum obtiene SUM(dv.cantidad) desde la tabla de detalle_venta. Si no hubiera productos asociados, devolvería 0 gracias a COALESCE."),
        ("RN08 — Registro obligatorio del método de pago", "JOIN con metodo_pago y pago; sin un método de pago válido e ingresado, la venta no aparecería en esta consolidación diaria."),
        ("RN13 — Conservación del precio histórico", "El monto_pago en la tabla pago refleja el total neto pagado en el momento de la transacción, el cual permanece inalterado."),
        ("RN14 — Disponibilidad de información histórica", "La consulta consolida y agrupa sobre todas las ventas del histórico sin filtrar registros, preservando la información completa.")
    ]
    add_apa7_rules_table(doc, 1, "Mapeo de Reglas de Negocio para el Criterio 1 (Ventas Diarias)", crit1_rules)
    
    p_why = doc.add_paragraph()
    p_why.paragraph_format.line_spacing = 1.15
    p_why.add_run("Columnas consultadas y por qué:\n").bold = True
    why_data = [
        ("v.fecha: ", "agrupa las transacciones por día, permitiendo a los propietarios conocer los días con mayor actividad comercial."),
        ("COUNT(DISTINCT v.id_venta): ", "número de transacciones únicas por fecha para medir el volumen físico de ventas diarias."),
        ("SUM(dv.cantidad) (en subquery): ", "suma total de unidades vendidas por fecha, mostrando el volumen físico de rotación de productos."),
        ("SUM(p.monto_pago): ", "ingreso total facturado por fecha, esencial para el control financiero diario.")
    ]
    for lbl, desc in why_data:
        r_lbl = p_why.add_run(f"  - {lbl}")
        r_lbl.bold = True
        p_why.add_run(f"{desc}\n")
    add_screenshot_image(doc, "vista_consultas_criterio_1.png", "Captura 2.4.1: Resultados de la consulta de Ventas Diarias consolidando fecha e ingresos.")
    
    # Criterio 2
    add_heading_styled(doc, "Criterio 2: Alertas de Stock y Reposición", level=3)
    add_code_block(doc,
        "SELECT\n"
        "    p.nombre AS Producto,\n"
        "    c.nombre AS Categoria,\n"
        "    um.abreviatura AS `Unidad Medida`,\n"
        "    p.stock AS `Stock Actual`,\n"
        "    COALESCE(SUM(dv.cantidad), 0) AS `Unidades Vendidas`,\n"
        "    CASE WHEN p.stock <= 20 THEN 'REPONER' ELSE 'OK' END AS `Estado Stock`\n"
        "FROM producto p\n"
        "JOIN categoria c ON p.id_categoria = c.id_categoria\n"
        "JOIN unidad_medida um ON p.id_unidad_medida = um.id_unidad_medida\n"
        "LEFT JOIN detalle_venta dv ON p.id_producto = dv.id_producto\n"
        "GROUP BY p.id_producto, um.abreviatura\n"
        "ORDER BY `Estado Stock` DESC, `Stock Actual` ASC"
    )
    
    crit2_rules = [
        ("RN05 — Gestión del inventario", "Monitorea el stock actual físico de cada producto para decidir cuándo abastecer."),
        ("RN06 — Clasificación obligatoria de productos", "JOIN con categoria c y muestra c.nombre, verificando que cada producto pertenezca a un rubro comercial."),
        ("RN07 — Identificación única de productos", "Agrupa por p.id_producto, que es la clave primaria de la entidad producto."),
        ("RN11 — Verificación de stock (< 20 unidades)", "El condicional CASE WHEN p.stock <= 20 THEN 'REPONER' implementa exactamente el límite de stock mínimo de seguridad de la tienda.")
    ]
    add_apa7_rules_table(doc, 2, "Mapeo de Reglas de Negocio para el Criterio 2 (Alertas de Stock)", crit2_rules)
    
    p_why = doc.add_paragraph()
    p_why.paragraph_format.line_spacing = 1.15
    p_why.add_run("Columnas consultadas y por qué:\n").bold = True
    why_data = [
        ("p.nombre: ", "identifica visualmente qué producto específico necesita reposición."),
        ("c.nombre: ", "categoría del producto, útil para coordinar con los proveedores del mismo rubro."),
        ("um.abreviatura: ", "indica la unidad de medida (Und, Kg) agregada para interpretar correctamente la magnitud del stock (nueva mejora)."),
        ("p.stock: ", "nivel de inventario actual en tiempo real para evaluar contra el umbral mínimo (RN11)."),
        ("SUM(dv.cantidad): ", "histórico total de unidades vendidas para determinar el nivel de rotación y la urgencia de compra."),
        ("Estado Stock: ", "clasificación binaria condicional (REPONER/OK) de acuerdo con el stock de seguridad.")
    ]
    for lbl, desc in why_data:
        r_lbl = p_why.add_run(f"  - {lbl}")
        r_lbl.bold = True
        p_why.add_run(f"{desc}\n")
    add_screenshot_image(doc, "vista_consultas_criterio_2.png", "Captura 2.4.2: Reporte de Alertas de Stock incluyendo la columna de Unidad de Medida (U.M.) y el estado de reposición.")

    # Criterio 3
    add_heading_styled(doc, "Criterio 3: Control de Vencimientos de Perecibles", level=3)
    add_code_block(doc,
        "SELECT\n"
        "    p.nombre AS Producto,\n"
        "    c.nombre AS Categoria,\n"
        "    p.fecha_caducidad AS `Fecha Vencimiento`,\n"
        "    CASE\n"
        "        WHEN p.fecha_caducidad IS NULL THEN 'No aplica'\n"
        "        WHEN p.fecha_caducidad <= CURDATE() THEN 'VENCIDO'\n"
        "        WHEN p.fecha_caducidad <= DATE_ADD(CURDATE(), INTERVAL 7 DAY) THEN 'POR VENCER'\n"
        "        ELSE 'VIGENTE'\n"
        "    END AS `Estado Caducidad`\n"
        "FROM producto p\n"
        "JOIN categoria c ON p.id_categoria = c.id_categoria\n"
        "WHERE p.fecha_caducidad IS NOT NULL\n"
        "   OR c.nombre IN ('Perecederos', 'Panaderia', 'Lacteos')\n"
        "ORDER BY\n"
        "    CASE WHEN `Estado Caducidad` = 'VENCIDO' THEN 1\n"
        "         WHEN `Estado Caducidad` = 'POR VENCER' THEN 2\n"
        "         WHEN `Estado Caducidad` = 'VIGENTE' THEN 3\n"
        "         ELSE 4 END ASC,\n"
        "    p.fecha_caducidad ASC"
    )
    
    crit3_rules = [
        ("RN06 — Clasificación obligatoria de productos", "JOIN con categoria y filtro de base para aplicar la lógica solo a los rubros definidos como perecederos."),
        ("RN12 — Registro de productos con fecha de vencimiento", "p.fecha_caducidad almacena físicamente el vencimiento. El condicional CASE evalúa el consumo límite contra el día actual.")
    ]
    add_apa7_rules_table(doc, 3, "Mapeo de Reglas de Negocio para el Criterio 3 (Control de Vencimientos)", crit3_rules)
    
    p_why = doc.add_paragraph()
    p_why.paragraph_format.line_spacing = 1.15
    p_why.add_run("Columnas consultadas y por qué:\n").bold = True
    why_data = [
        ("p.nombre: ", "nombre del producto perecible para ubicar físicamente el artículo en tienda."),
        ("c.nombre: ", "rubro de categoría para priorizar el descarte por secciones (Panadería, Lácteos, etc.)."),
        ("p.fecha_caducidad: ", "fecha de expiración registrada. Se utiliza para el cálculo de la vigencia."),
        ("Estado Caducidad: ", "clasifica en VENCIDO (retirar de góndola), POR VENCER (aplicar descuentos en los próximos 7 días) o VIGENTE (consumo seguro).")
    ]
    for lbl, desc in why_data:
        r_lbl = p_why.add_run(f"  - {lbl}")
        r_lbl.bold = True
        p_why.add_run(f"{desc}\n")
    add_screenshot_image(doc, "vista_consultas_criterio_3.png", "Captura 2.4.3: Listado de Control de Vencimientos de productos de panadería y lácteos.")

    # Criterio 4
    add_heading_styled(doc, "Criterio 4: Resumen de Conciliación de Métodos de Pago", level=3)
    add_code_block(doc,
        "SELECT\n"
        "    tp.nombre AS `Metodo Pago`,\n"
        "    COUNT(mp.id_venta) AS `Num Ventas`,\n"
        "    SUM(p.monto_pago) AS `Monto Total`,\n"
        "    ROUND((COUNT(mp.id_venta) * 100.0 / COALESCE(\n"
        "        (SELECT NULLIF(COUNT(*), 0) FROM metodo_pago), 1\n"
        "    )), 2) AS `Porcentaje Ventas`\n"
        "FROM tipo_pago tp\n"
        "LEFT JOIN metodo_pago mp ON tp.id_tipo_pago = mp.id_tipo_pago\n"
        "LEFT JOIN pago p ON mp.id_pago = p.id_pago\n"
        "GROUP BY tp.id_tipo_pago\n"
        "ORDER BY `Monto Total` DESC"
    )
    
    crit4_rules = [
        ("RN08 — Registro obligatorio del método de pago", "Verifica la relación de cada método (Efectivo, Yape, PLIN, Tarjeta) con sus respectivas boletas registradas."),
        ("RN14 — Disponibilidad de información histórica", "Suma y consolida montos sobre el histórico completo sin exclusión de registros de pago.")
    ]
    add_apa7_rules_table(doc, 4, "Mapeo de Reglas de Negocio para el Criterio 4 (Métodos de Pago)", crit4_rules)
    
    p_why = doc.add_paragraph()
    p_why.paragraph_format.line_spacing = 1.15
    p_why.add_run("Columnas consultadas y por qué:\n").bold = True
    why_data = [
        ("tp.nombre: ", "nombre del tipo de pago (ej. Efectivo, Yape, PLIN, Tarjeta) para la clasificación visual."),
        ("COUNT(mp.id_venta): ", "número de transacciones por método para medir el comportamiento de uso del cliente."),
        ("SUM(p.monto_pago): ", "dinero total ingresado por cada vía, vital para arqueo de caja física y conciliación bancaria digital."),
        ("Porcentaje Ventas: ", "porcentaje relativo de uso de cada modalidad para toma de decisiones comerciales y operativas.")
    ]
    for lbl, desc in why_data:
        r_lbl = p_why.add_run(f"  - {lbl}")
        r_lbl.bold = True
        p_why.add_run(f"{desc}\n")
    add_screenshot_image(doc, "vista_consultas_criterio_4.png", "Captura 2.4.4: Resumen de facturación porcentual según el método de pago registrado.")

    # Criterio 5
    add_heading_styled(doc, "Criterio 5: Horarios de Mayor Actividad y Afluencia", level=3)
    add_code_block(doc,
        "SELECT\n"
        "    HOUR(v.hora) AS `Hora Del Dia`,\n"
        "    COUNT(DISTINCT v.id_venta) AS `Num Ventas`,\n"
        "    COALESCE(SUM(p.monto_pago), 0) AS `Ingresos Totales`,\n"
        "    ROUND(AVG(p.monto_pago), 2) AS `Ticket Promedio`\n"
        "FROM venta v\n"
        "JOIN metodo_pago mp ON v.id_venta = mp.id_venta\n"
        "JOIN pago p ON mp.id_pago = p.id_pago\n"
        "GROUP BY HOUR(v.hora)\n"
        "ORDER BY `Num Ventas` DESC"
    )
    
    crit5_rules = [
        ("RN02 — Horario de atención variable", "Analiza el volumen comercial horario para tomar decisiones sobre cambios en la hora de apertura y cierre de la tienda."),
        ("RN08 — Registro obligatorio del método de pago", "JOIN con las tablas operativas de pagos para obtener el monto pagado histórico de las ventas registradas."),
        ("RN14 — Información histórica disponible", "Agrupa el histórico transaccional completo del archivo plano cargado.")
    ]
    add_apa7_rules_table(doc, 5, "Mapeo de Reglas de Negocio para el Criterio 5 (Horarios de Actividad)", crit5_rules)
    
    p_why = doc.add_paragraph()
    p_why.paragraph_format.line_spacing = 1.15
    p_why.add_run("Columnas consultadas y por qué:\n").bold = True
    why_data = [
        ("HOUR(v.hora): ", "extrae la hora (0-23) de la venta para agrupar las transacciones por intervalos horarios."),
        ("COUNT(DISTINCT v.id_venta): ", "volumen de ventas por hora para identificar los picos de afluencia física de clientes."),
        ("SUM(p.monto_pago): ", "recaudación monetaria total por hora para evaluar la rentabilidad del intervalo."),
        ("AVG(p.monto_pago): ", "gasto promedio de los clientes (ticket promedio) en ese bloque horario.")
    ]
    for lbl, desc in why_data:
        r_lbl = p_why.add_run(f"  - {lbl}")
        r_lbl.bold = True
        p_why.add_run(f"{desc}\n")
    add_screenshot_image(doc, "vista_consultas_criterio_5.png", "Captura 2.4.5: Análisis horario indicando ticket promedio y cantidad de ventas.")

    doc.add_page_break()

    # 2.5 Reportes
    add_heading_styled(doc, "2.5. Módulo Relaciones & Co-ocurrencias", level=2)
    add_paragraph_normal(doc, 
        "Finalidad: Muestra las tendencias del comportamiento de compra. En el panel izquierdo lista los productos más vendidos en intervalos de tiempo, mientras que en el panel derecho aplica un análisis de co-ocurrencia para recomendar combinaciones de productos recurrentes."
    )
    add_screenshot_image(doc, "vista_reportes.png", "Captura 2.5: Vista de Relaciones & Top conteniendo la tabla de co-ocurrencia y los más vendidos.")
    
    add_paragraph_normal(doc, "Este módulo es implementado en el archivo `interfaz.py` (líneas 1192–1278).", italic=True)
    
    # Consulta 3.1
    add_heading_styled(doc, "Consulta 3.1: Top Productos Más Vendidos", level=3)
    add_code_block(doc,
        "SELECT p.nombre, SUM(d.cantidad) AS total_vendido,\n"
        "       (SUM(d.cantidad) * p.precio_unitario) AS ingresos\n"
        "FROM detalle_venta d\n"
        "JOIN producto p ON d.id_producto = p.id_producto\n"
        "JOIN venta v ON d.id_venta = v.id_venta\n"
        "WHERE v.fecha >= DATE_SUB(CURDATE(), INTERVAL {dias} DAY)\n"
        "GROUP BY p.id_producto\n"
        "ORDER BY total_vendido DESC\n"
        "LIMIT 10"
    )
    
    crit3_1_rules = [
        ("RN03 — Asociación de productos a venta", "JOIN entre detalle_venta y venta, asegurando que solo se evalúan productos efectivamente vendidos."),
        ("RN13 — Conservación del precio histórico", "Calcula los ingresos en base a la rotación de cantidad vendida histórica."),
        ("RN14 — Información histórica disponible", "Filtra de manera temporal por fecha pero mantiene el registro global sin eliminaciones.")
    ]
    add_apa7_rules_table(doc, 6, "Mapeo de Reglas de Negocio para el Top de Productos", crit3_1_rules)
    
    p_why = doc.add_paragraph()
    p_why.paragraph_format.line_spacing = 1.15
    p_why.add_run("Columnas consultadas y por qué:\n").bold = True
    why_data = [
        ("p.nombre: ", "nombre del producto comercializado."),
        ("SUM(d.cantidad): ", "volumen de unidades vendidas en el intervalo para medir rotación comercial."),
        ("ingresos: ", "ingreso total calculado multiplicando la cantidad total vendida por el precio unitario del producto."),
        ("LIMIT 10: ", "limita el reporte al Top 10 para focalización comercial.")
    ]
    for lbl, desc in why_data:
        r_lbl = p_why.add_run(f"  - {lbl}")
        r_lbl.bold = True
        p_why.add_run(f"{desc}\n")

    # Consulta 3.2
    add_heading_styled(doc, "Consulta 3.2: Co-ocurrencia / Market Basket Analysis", level=3)
    add_code_block(doc,
        "SELECT\n"
        "    p1.nombre AS producto_A,\n"
        "    p2.nombre AS producto_B,\n"
        "    COUNT(*) AS veces_juntos\n"
        "FROM detalle_venta d1\n"
        "JOIN detalle_venta d2 ON d1.id_venta = d2.id_venta AND d1.id_producto < d2.id_producto\n"
        "JOIN producto p1 ON d1.id_producto = p1.id_producto\n"
        "JOIN producto p2 ON d2.id_producto = p2.id_producto\n"
        "GROUP BY d1.id_producto, d2.id_producto\n"
        "ORDER BY veces_juntos DESC\n"
        "LIMIT 10"
    )
    
    crit3_2_rules = [
        ("RN03 — Asociación de productos a venta", "Self-JOIN de la tabla de detalle_venta utilizando el identificador id_venta, permitiendo relacionar múltiples productos comprados en un mismo ticket."),
        ("RN14 — Información histórica disponible", "Analiza la totalidad de los tickets históricos para encontrar patrones robustos de compra conjunta.")
    ]
    add_apa7_rules_table(doc, 7, "Mapeo de Reglas de Negocio para el Análisis de Co-ocurrencia", crit3_2_rules)
    
    p_why = doc.add_paragraph()
    p_why.paragraph_format.line_spacing = 1.15
    p_why.add_run("Columnas consultadas y por qué:\n").bold = True
    why_data = [
        ("p1.nombre y p2.nombre: ", "nombres de la pareja de productos comprados de manera conjunta."),
        ("COUNT(*): ", "mide la frecuencia (número de tickets) en que ambos productos aparecieron en la misma boleta. La restricción d1.id_producto < d2.id_producto previene duplicados en espejo (evita A+B y B+A)."),
        ("LIMIT 10: ", "despliega las 10 asociaciones más fuertes para estrategias de venta cruzada.")
    ]
    for lbl, desc in why_data:
        r_lbl = p_why.add_run(f"  - {lbl}")
        r_lbl.bold = True
        p_why.add_run(f"{desc}\n")

    doc.add_page_break()

    # --- TABLA RESUMEN FINAL ---
    add_heading_styled(doc, "3. Resumen General de Reglas de Negocio por Módulo", level=1)
    
    summary_data = [
        ("RN01", "Administrado por dos responsables", "(No implementado en consultas — decisión de negocio)"),
        ("RN02", "Horario de atención variable", "Criterio 5 — Horarios de Mayor Actividad (línea 1590)"),
        ("RN03", "Asociación obligatoria productos-venta", "Criterio 1 (línea 1437), Reportes (líneas 1205, 1232), Registrar Venta (línea 697)"),
        ("RN04", "Control de stock por venta", "Registrar Venta — verificación y descuento (líneas 663, 704)"),
        ("RN05", "Gestión del inventario", "Criterio 2 — Alertas de Stock (línea 1478), Dashboard (línea 372)"),
        ("RN06", "Clasificación obligatoria de productos", "Criterio 2 (línea 1486), Criterio 3 (línea 1524), Carga Inicial (línea 144)"),
        ("RN07", "Identificación única (SKU)", "Carga Inicial (línea 142), estructura de tabla producto"),
        ("RN08", "Método de pago obligatorio", "Criterio 4 (línea 1555), Registrar Venta (línea 687), Carga Tipos Pago (línea 154)"),
        ("RN09", "Asociación opcional de clientes", "Registrar Venta — id_cliente nullable (línea 679), Carga Clientes (línea 150)"),
        ("RN10", "Identificación única de clientes", "Carga Clientes — PK id_cliente (línea 150), estructura de tabla cliente"),
        ("RN11", "Verificación de stock < 20", "Criterio 2 — CASE WHEN p.stock <= 20 (línea 1484), Dashboard (línea 372)"),
        ("RN12", "Fecha de vencimiento en perecibles", "Criterio 3 — fecha_caducidad (línea 1516)"),
        ("RN13", "Precio histórico inalterable", "Registrar Venta — precio_unitario_venta (línea 697), Criterio 1 (línea 1442)"),
        ("RN14", "Información histórica preservada", "Todos los módulos — ninguna consulta elimina datos; solo SELECTs y INSERTs sobre el histórico")
    ]
    add_apa7_summary_table(doc, 8, "Mapeo General de Reglas de Negocio en la Estructura de tiendaPanDulce", summary_data)

    doc.add_page_break()

    # --- MEJORAS TÉCNICAS ---
    add_heading_styled(doc, "4. Resumen de Cambios y Mejoras Técnicas", level=1)
    
    add_paragraph_normal(doc, 
        "Para responder a la solicitud del usuario, se aplicaron dos modificaciones estructurales en la base de datos "
        "y en la interfaz gráfica del proyecto. A continuación se detallan sus implicancias técnicas y de diseño:"
    )
    
    add_heading_styled(doc, "4.1. Columna de Unidad de Medida", level=2)
    add_paragraph_normal(doc, 
        "Anteriormente, el sistema no visualizaba la unidad de medida (ej. unidades, kilogramos, litros) de forma integrada, lo que dificultaba "
        "el entendimiento físico del inventario disponible. Para remediar esto:\n"
        "• Se implementó un JOIN formal a la tabla catalogo `unidad_medida` dentro de las consultas SQL del script de la interfaz (`interfaz.py`).\n"
        "• Se modificó la vista de Inventario añadiendo la columna 'U.M.' a la tabla del Treeview. Ahora muestra dinámicamente si el stock del producto "
        "se mide en 'Und' (Unidades) u otra abreviación registrada.\n"
        "• Se actualizó el modal flotante de creación de nuevos productos, agregando un selector desplegable OptionMenu que extrae las unidades "
        "de medida habilitadas en la base de datos MySQL, permitiendo al usuario asignar una unidad específica al producto en lugar de insertar un valor estático por defecto.\n"
        "• Se integró el campo de Unidad de Medida en el reporte del Criterio 2 (Alertas de Stock), brindando contexto de inventario en el área analítica."
    )
    
    add_heading_styled(doc, "4.2. Estandarización de Stock como Float", level=2)
    add_paragraph_normal(doc, 
        "Originalmente el stock se representaba como valores enteros, limitando la venta y el control de artículos vendidos al peso o de forma fraccional. "
        "Con la nueva actualización:\n"
        "• La columna `stock` en la tabla física `producto` y en la inserción de detalles de venta se estandarizó en tipo de datos flotante (`Float`).\n"
        "• Durante la importación de datos históricos mediante `importador.py`, se asegura la conversión de existencias a formato decimal.\n"
        "• Cada uno de los cientos de productos deducidos e importados del archivo plano CSV (`datostiendas.csv`) es cargado con un stock inicial exacto de `100.0` unidades, "
        "expresado como float en los payloads SQL.\n"
        "• Las transacciones de caja, actualización de stock rápida e ingresos manuales en `interfaz.py` validan y procesan de forma nativa variables decimales, "
        "garantizando que no se pierdan fracciones en los saldos físicos del almacén."
    )

    output_filename = "reporte_proyecto.docx"
    doc.save(output_filename)
    print(f"\n[+] ¡Documento Word '{output_filename}' generado exitosamente con estructura simplificada y estilo APA 7!")

if __name__ == "__main__":
    create_project_document()
