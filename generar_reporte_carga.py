import os
import zlib
import base64
import urllib.request
import datetime
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# 1. FUNCIONES AUXILIARES: CODIFICACIÓN Y DESCARGA DE DIAGRAMAS DESDE PLANTUML
# ---------------------------------------------------------------------------

def plantuml_encode(text):
    utf8_data = text.encode('utf-8')
    compressor = zlib.compressobj(zlib.Z_DEFAULT_COMPRESSION, zlib.DEFLATED, -15)
    compressed_data = compressor.compress(utf8_data) + compressor.flush()
    
    standard_b64 = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    plantuml_b64 = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"
    translation = bytes.maketrans(standard_b64, plantuml_b64)
    
    encoded = base64.b64encode(compressed_data).translate(translation)
    return encoded.decode('utf-8')

def download_diagram(uml_code, output_path):
    print(f"[*] Codificando y descargando diagrama para: {output_path}")
    encoded = plantuml_encode(uml_code)
    url = f"http://www.plantuml.com/plantuml/png/{encoded}"
    
    try:
        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'Mozilla/5.0'}
        )
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with urllib.request.urlopen(req) as response, open(output_path, "wb") as out_file:
            out_file.write(response.read())
        print(f"[+] Diagrama descargado correctamente: {output_path}")
    except Exception as e:
        print(f"[!] Error al descargar el diagrama {output_path}: {e}")

# ---------------------------------------------------------------------------
# 2. CAPTURA DE CÓDIGO A IMAGEN
# ---------------------------------------------------------------------------

def render_code_to_image(source_path, output_image_path, start_line, end_line):
    if not os.path.exists(source_path):
        print(f"[!] Archivo {source_path} no encontrado para captura de código.")
        return
        
    with open(source_path, 'r', encoding='utf-8') as f:
        all_lines = f.readlines()
        
    lines = all_lines[start_line - 1 : end_line]
    
    width = 950
    height = len(lines) * 22 + 40
    
    img = Image.new("RGB", (width, height), color="#f4f7f4")
    draw = ImageDraw.Draw(img)
    
    try:
        font = ImageFont.truetype("/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf", 13)
    except IOError:
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13)
        except IOError:
            font = ImageFont.load_default()
        
    y = 20
    for idx, line in enumerate(lines, start_line):
        draw.text((15, y), f"{idx:3d} | ", font=font, fill="#888888")
        draw.text((70, y), line.rstrip(), font=font, fill="#132a13")
        y += 22
        
    os.makedirs(os.path.dirname(output_image_path), exist_ok=True)
    img.save(output_image_path)
    print(f"[+] Captura de código generada: {output_image_path}")

# ---------------------------------------------------------------------------
# 3. ESTILIZADO DE WORD (APA 7 & PALETA VERDE)
# ---------------------------------------------------------------------------

COLOR_PRIMARY_HEX = "132A13"   # Verde oscuro para encabezados principales
COLOR_SECONDARY_HEX = "2B7A43" # Verde terracota para subtítulos
COLOR_ACCENT_HEX = "556B2F"    # Verde oliva

def set_cell_background(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)

def set_cell_bottom_border(cell, hex_color="000000", sz="8"):
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{hex_color}"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(tcBorders)

def set_table_apa7_borders(table):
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

def add_heading_styled(doc, text, level):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    
    run = p.add_run(text)
    run.font.name = "Arial"
    run.bold = True
    
    if level == 1:
        run.font.size = Pt(16)
        run.font.color.rgb = RGBColor(19, 42, 19)
    elif level == 2:
        run.font.size = Pt(13)
        run.font.color.rgb = RGBColor(43, 122, 67)
    else:
        run.font.size = Pt(11.5)
        run.font.color.rgb = RGBColor(85, 107, 47)
    return p

def add_paragraph_normal(doc, text, bold_prefix=None, space_after=10, italic=False):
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

def add_code_block(doc, text):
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

def add_image_centered(doc, filepath, caption):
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

def add_apa7_table(doc, num_table, title_table, headers, data):
    p_num = doc.add_paragraph()
    p_num.paragraph_format.space_before = Pt(10)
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

    table = doc.add_table(rows=len(data) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_apa7_borders(table)
    
    for col_idx, h_text in enumerate(headers):
        cell = table.rows[0].cells[col_idx]
        cell.text = h_text
        run = cell.paragraphs[0].runs[0]
        run.font.name = "Arial"
        run.font.size = Pt(9.5)
        run.bold = True
        run.font.color.rgb = RGBColor(0, 0, 0)
        set_cell_bottom_border(cell)
        
    for row_idx, row_data in enumerate(data, 1):
        row = table.rows[row_idx]
        for col_idx, text_val in enumerate(row_data):
            cell = row.cells[col_idx]
            cell.text = str(text_val)
            run = cell.paragraphs[0].runs[0]
            run.font.name = "Arial"
            run.font.size = Pt(9.5)
            run.font.color.rgb = RGBColor(51, 51, 51)
            
    doc.add_paragraph()

# ---------------------------------------------------------------------------
# 4. CONSTRUCCIÓN DEL DOCUMENTO
# ---------------------------------------------------------------------------

def main():
    # Descargar diagramas en PNG
    download_diagram("""
@startuml
skinparam handwritten false
skinparam roundcorner 10
skinparam linetype ortho
skinparam ActivityBackgroundColor #FEFEFE
skinparam ActivityBorderColor #333333

package "EXTRACT (Extracción)" #LightBlue {
  [Archivo de Datos (CSV/Excel)] --> [Pandas DataFrame] : "Lectura en memoria"
  [.env (Configuración)] --> [Credenciales DB] : "Variables de Entorno"
}

package "TRANSFORM (Transformación)" #LightYellow {
  [Pandas DataFrame] --> [Estandarizar Columnas] : "Mapeo de Sinónimos"
  [Estandarizar Columnas] --> [Limpieza de Nulos] : "Filtrar filas inválidas"
  [Limpieza de Nulos] --> [Formatear Fechas/Horas] : "Conversión MySQL"
  [Formateo de Fechas/Horas] --> [Deduplicación & Agrupación] : "Unificar Transaction_ID y\\nsumar cantidades de detalles"
}

package "LOAD (Carga)" #LightGreen {
  [Deduplicación & Agrupación] --> [Bulk Ingestion (Chunks 3k)] : "SQLAlchemy + SQL nativo"
  [Credenciales DB] --> [Recreación de Tablas] : "Base.metadata.create_all()"
  [Recreación de Tablas] --> [Base de Datos MySQL] : "Esquema de 10 Tablas"
  [Bulk Ingest (Chunks 3k)] --> [Base de Datos MySQL] : "Inserción ordenada jerárquicamente"
}
@enduml
""", "assets/screenshots/diagrama_pipeline_etl.png")

    download_diagram("""
@startuml
skinparam ActivityBackgroundColor #FEFEFE
skinparam ActivityBorderColor #333333
skinparam StartConfirmcolor #Green
skinparam EndConfirmcolor #Red

start
:Cargar variables de entorno (.env);
:Conectar a MySQL y crear DB si no existe;
:Definir y crear esquema físico (10 tablas);
:Truncar tablas en orden inverso (limpieza completa);
:Cargar archivo con Pandas (CSV o Excel);
:Estandarizar nombres de columnas (Sinónimos);
:Limpiar filas con campos obligatorios nulos;
:Convertir fechas y horas (descartar NaT/corruptas);
:Insertar catálogos base (Sexo, U.M., Categoría, Tipo de Pago);
:Deduplicar e insertar Clientes y Productos;
:Deduplicar e insertar Ventas y Pagos;
:Insertar Conexiones de Pago (metodo_pago);
:Agrupar detalles duplicados y sumar cantidad;
:Insertar Detalles de Venta en Chunks (bulk_insert_fast);
:Mostrar tiempo total y finalizar;
stop
@enduml
""", "assets/screenshots/diagrama_flujo_etl.png")
    
    # Generar capturas con las líneas exactas revisadas del código
    render_code_to_image("importador.py", "assets/screenshots/code_bulk_insert.png", start_line=27, end_line=45)
    render_code_to_image("importador.py", "assets/screenshots/code_db_connection.png", start_line=50, end_line=60)
    render_code_to_image("importador.py", "assets/screenshots/code_truncates.png", start_line=293, end_line=305)
    render_code_to_image("importador.py", "assets/screenshots/code_column_mapping.png", start_line=153, end_line=187)
    render_code_to_image("importador.py", "assets/screenshots/code_catalogs.png", start_line=360, end_line=429)
    render_code_to_image("importador.py", "assets/screenshots/code_customers_products.png", start_line=432, end_line=490)
    render_code_to_image("importador.py", "assets/screenshots/code_sales_payments.png", start_line=493, end_line=545)
    render_code_to_image("importador.py", "assets/screenshots/code_details_aggr.png", start_line=547, end_line=567)
    render_code_to_image("interfaz.py", "assets/screenshots/code_gui_forecast.png", start_line=1625, end_line=1690)
    render_code_to_image("interfaz.py", "assets/screenshots/code_gui_import.png", start_line=1696, end_line=1755)

    # Crear Documento de Word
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
    run_title = p_title.add_run("REPORTE TÉCNICO DETALLADO: PIPELINE DE CARGA DE DATOS")
    run_title.font.name = "Arial"
    run_title.font.size = Pt(22)
    run_title.bold = True
    run_title.font.color.rgb = RGBColor(19, 42, 19)
    
    p_subtitle = doc.add_paragraph()
    p_subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_sub = p_subtitle.add_run("Ingesta Masiva de Archivos Planos (ETL) e Integración Asíncrona con el Sistema POS")
    run_sub.font.name = "Arial"
    run_sub.font.size = Pt(13)
    run_sub.font.color.rgb = RGBColor(43, 122, 67)
    
    for _ in range(6):
        doc.add_paragraph()
        
    p_meta = doc.add_paragraph()
    p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_runs = [
        ("Proyecto: ", True), ("tiendaPanDulce - Ingesta de Ventas e Inventario\n", False),
        ("Curso: ", True), ("Bases de Datos II (BD3)\n", False),
        ("Fecha de Reporte: ", True), (f"{datetime.date.today().strftime('%d/%m/%Y')}\n", False),
        ("Entorno Operativo: ", True), ("MySQL Server 8.0 & Python 3 CustomTkinter Desktop GUI", False)
    ]
    for text_val, is_bold in meta_runs:
        run = p_meta.add_run(text_val)
        run.font.name = "Arial"
        run.font.size = Pt(10.5)
        run.bold = is_bold
        run.font.color.rgb = RGBColor(51, 51, 51)
        
    doc.add_page_break()

    # --- INTRODUCCIÓN ---
    add_heading_styled(doc, "Introducción", level=1)
    add_paragraph_normal(doc, 
        "El presente informe expandido tiene como objetivo analizar de forma exhaustiva el diseño conceptual, "
        "algorítmico y la implementación física del sistema de carga de datos para la aplicación tiendaPanDulce. "
        "Este módulo se encarga de poblar de manera íntegra un modelo relacional de 10 tablas a partir de "
        "un archivo plano de origen (como datostiendas.csv), que almacena más de 290,000 registros transaccionales "
        "históricos."
    )
    add_paragraph_normal(doc, 
        "La arquitectura de software combina el poder analítico de Pandas en la etapa de transformación "
        "con la flexibilidad y seguridad de SQLAlchemy ORM y PyMySQL en la etapa de carga. Asimismo, "
        "se detalla cómo se integra de forma asíncrona mediante multihilos en la interfaz gráfica del punto "
        "de venta (POS) y la incorporación de modelos matemáticos avanzados de minería de datos (Regresión Lineal) "
        "para el pronóstico y la toma de decisiones comerciales futuras."
    )

    # --- SECCIÓN 1: ARQUITECTURA GENERAL ---
    add_heading_styled(doc, "1. Arquitectura del Proceso ETL", level=1)
    add_image_centered(
        doc, 
        "assets/screenshots/diagrama_pipeline_etl.png", 
        "Figura 1.1: Tubería (Pipeline) de datos ETL desde la extracción del archivo origen hasta MySQL."
    )

    # --- SECCIÓN 2: ALGORITMO DETALLADO ---
    add_heading_styled(doc, "2. Algoritmo del Importador (importador.py)", level=1)
    add_image_centered(
        doc, 
        "assets/screenshots/diagrama_flujo_etl.png", 
        "Figura 2.1: Diagrama de flujo secuencial del algoritmo del importador masivo."
    )

    # --- SECCIÓN 3: EXPLICACIÓN DETALLADA DEL CÓDIGO DE CARGA ---
    add_heading_styled(doc, "3. Explicación Detallada de la Ingesta en Código", level=1)
    add_paragraph_normal(doc, 
        "A continuación se presenta un desglose paso a paso del código del importador. Cada sección crítica de "
        "importador.py es expuesta con su captura de pantalla correspondiente y analizada minuciosamente para "
        "comprender las decisiones técnicas detrás de la implementación."
    )

    # 3.1 Conexión y Control
    add_heading_styled(doc, "3.1. Conexión de Control y Creación Física de la Base de Datos", level=2)
    add_image_centered(
        doc, 
        "assets/screenshots/code_db_connection.png", 
        "Figura 3.1: Conexión mediante PyMySQL y creación de la base de datos en caso de ausencia."
    )
    add_paragraph_normal(doc, 
        "Líneas 50–60: Se establece una conexión temporal sin especificar el nombre de la base de datos. Se abre un "
        "cursor para ejecutar 'CREATE DATABASE IF NOT EXISTS tiendaPanDulce CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;'. "
        "Esto asegura que la codificación soporte caracteres en español (tildes, eñes) antes de cerrar la conexión de control."
    )

    # 3.2 Limpieza Previa
    add_heading_styled(doc, "3.2. Purgado y Limpieza Previa (Truncamiento Jerárquico)", level=2)
    add_image_centered(
        doc, 
        "assets/screenshots/code_truncates.png", 
        "Figura 3.2: Desactivación temporal de llaves foráneas y vaciado de las 10 tablas."
    )
    add_paragraph_normal(doc, 
        "Líneas 293–305: Se encapsula el purgado dentro de una transacción (`engine.begin()`). Se ejecuta "
        "`SET FOREIGN_KEY_CHECKS = 0;` para suspender el control relacional. Esto permite realizar `TRUNCATE TABLE` "
        "sobre cada una de las 10 tablas de forma inmediata y en cualquier orden sin generar excepciones. Al finalizar, "
        "se reactiva el control mediante `SET FOREIGN_KEY_CHECKS = 1;` preservando la integridad operativa."
    )

    # 3.3 Mapeo y Normalización
    add_heading_styled(doc, "3.3. Fase de Estandarización y Mapeo de Sinónimos de Columnas", level=2)
    add_image_centered(
        doc, 
        "assets/screenshots/code_column_mapping.png", 
        "Figura 3.3: Diccionario de mapeo de sinónimos de columnas para importación."
    )
    add_paragraph_normal(doc, 
        "Líneas 153–187: El diccionario `mapa_sinonimos` asocia cada columna objetivo a una lista de nombres comunes "
        "en inglés o español (incluyendo variaciones con tildes y espacios). El método renombra el DataFrame utilizando "
        "el método `df.rename(columns=rename_dict)` de Pandas."
    )

    # 3.4 Ingesta de Catálogos
    add_heading_styled(doc, "3.4. Carga de Catálogos Base (Tablas Maestras)", level=2)
    add_image_centered(
        doc, 
        "assets/screenshots/code_catalogs.png", 
        "Figura 3.4: Inyección y mapeo intermedio de las tablas maestras de catálogo."
    )
    add_paragraph_normal(doc, 
        "Líneas 360–429: Se ejecutan de manera sucesiva las cargas de:\n"
        "• Sexo: Extrae géneros únicos presentes en la columna 'Gender' e inserta de forma directa.\n"
        "• UnidadMedida: Se crea por defecto la unidad 'UN' (Unidad, Und) requerida por el esquema.\n"
        "• Categoría: Obtiene las categorías de producto únicas, genera un ID correlativo ('CAT-1', 'CAT-2'...), realiza el insert y construye en memoria un diccionario de mapeo (`mapa_categorias`) que asocia el nombre de la categoría con su ID autogenerado.\n"
        "• TipoPago: Normaliza los métodos de pago detectados (ej. 'Cash' pasa a 'Efectivo', 'PayPal' a 'Yape') y mapea los resultados a IDs de tipo de pago ('TP-1', 'TP-2'...) guardados en `mapa_tipos_pago`."
    )

    # 3.5 Clientes y Productos
    add_heading_styled(doc, "3.5. Carga y Deduplicación Vectorizada de Clientes y Productos", level=2)
    add_image_centered(
        doc, 
        "assets/screenshots/code_customers_products.png", 
        "Figura 3.5: Lógica de procesamiento masivo y deduplicación de Clientes y Productos."
    )
    add_paragraph_normal(doc, 
        "Líneas 432–490:\n"
        "• Clientes: Para evitar bucles iterativos lentos (`iterrows`), se realiza un procesamiento vectorizado en Pandas. "
        "Se extrae un DataFrame deduplicado por `Customer_ID`. Los nombres completos se separan vectorialmente en Nombre y "
        "Apellido mediante un split rápido. Los arreglos resultantes se empaquetan en una lista de diccionarios que es inyectada "
        "mediante `bulk_insert_fast`.\n"
        "• Productos: Se extraen los productos únicos por nombre. Para cada producto se concatena la marca y el tipo "
        "en la columna 'descripción', se le asocia la FK de la categoría usando el diccionario `mapa_categorias` cargado previamente "
        "en memoria, y se le asigna un stock base por defecto de 100.0 unidades. Al final, se inyecta y se mapea su ID interno (`mapa_productos`)."
    )

    # 3.6 Ventas y Pagos
    add_heading_styled(doc, "3.6. Carga de Datos Transaccionales: Ventas y Pagos", level=2)
    add_image_centered(
        doc, 
        "assets/screenshots/code_sales_payments.png", 
        "Figura 3.6: Inserción jerárquica de Ventas, Pagos y Metodos de Pago."
    )
    add_paragraph_normal(doc, 
        "Líneas 493–545: Para optimizar el tiempo de respuesta, se realiza la carga masiva en paralelo de tres "
        "tablas operativas. Primero se extrae el DataFrame deduplicado de ventas. Se inyecta el lote en la tabla `venta` (respetando "
        "la FK del cliente). De forma inmediata, se inyectan los montos acumulados en la tabla `pago` (con prefijo PAG-ID). "
        "Finalmente, se asocian ambos elementos junto al tipo de pago en la tabla asociativa `metodo_pago`."
    )

    # 3.7 Agregación y Detalles
    add_heading_styled(doc, "3.7. Agregación de Detalles de Venta y Resolución de Claves Compuestas", level=2)
    add_image_centered(
        doc, 
        "assets/screenshots/code_details_aggr.png", 
        "Figura 3.7: Agregación de detalles redundantes e inserción final en lotes."
    )
    add_paragraph_normal(doc, 
        "Líneas 547–567: Se ejecuta el método `tratamiento_de_duplicados()` que agrupa los registros por la pareja "
        "`(id_venta, products)`. Suma la columna `Total_Purchases` (cantidad acumulada) y conserva el primer precio unitario "
        "encontrado. Posteriormente, los nombres de productos son reemplazados por sus FK correspondientes (`PROD-XXX`) usando "
        "el diccionario `mapa_productos`. La lista final es inyectada masivamente con la función `bulk_insert_fast`."
    )

    # 3.8 Bulk Ingest
    add_heading_styled(doc, "3.8. Algoritmo de Inserción Masiva por Bloques (Bulk Ingestion)", level=2)
    add_image_centered(
        doc, 
        "assets/screenshots/code_bulk_insert.png", 
        "Figura 3.8: Algoritmo dinámico de bulk insert en chunks de 3,000 registros."
    )
    add_paragraph_normal(doc, 
        "Líneas 27–45: La función recibe la tabla, las columnas y una lista de diccionarios. Divide la lista en bloques "
        "de tamaño `chunk_size` (3,000). Para cada bloque, genera dinámicamente marcadores de parámetros indexados y "
        "ejecuta la inyección en una única consulta SQL múltiple. Esto reduce de horas a segundos la escritura física en MySQL."
    )

    doc.add_page_break()

    # --- SECCIÓN 4: MODELO DE MINERÍA DE DATOS Y PREDICCIÓN (CRITERIO 6) ---
    add_heading_styled(doc, "4. Modelo Predictivo para Apoyo de Decisiones (Minería de Datos)", level=1)
    add_paragraph_normal(doc,
        "En consonancia con el objetivo principal del proyecto ('Diseño e implementación de base de datos para analizar "
        "consumo y apoyar decisiones usando minería de datos'), se ha incorporado en el sistema un motor predictivo "
        "para el pronóstico de ingresos comerciales futuros. Este se encuentra integrado como el Criterio 6 dentro de la "
        "sección de Consultas Avanzadas."
    )
    add_paragraph_normal(doc,
        "La base matemática del modelo es una Regresión Lineal Simple por Mínimos Cuadrados. El algoritmo extrae el "
        "historial acumulado diario de facturación física desde MySQL y calcula la recta de tendencia (y = mx + b). "
        "Posteriormente, proyecta las ventas esperadas para los próximos 7 días calendarios y determina si la tendencia "
        "general es creciente (lo que sugiere abastecer inventario para evitar quiebres) o decreciente (lo que sugiere "
        "lanzar promociones o descuentos para estimular la demanda)."
    )
    
    crit6_rules = [
        ("RN05 — Gestión del inventario", "Permite prever si la demanda del local está creciendo, ayudando a planificar compras mayores a proveedores para evitar quiebres de existencias."),
        ("RN14 — Disponibilidad de información histórica", "Entrena el modelo matemático usando el consolidado histórico completo de la tabla pago y venta sin perder información.")
    ]
    add_apa7_table(doc, 2, "Mapeo de Reglas de Negocio para el Modelo de Predicción (Criterio 6)", ["Regla de Negocio", "Relación con la Predicción"], crit6_rules)

    add_image_centered(
        doc, 
        "assets/screenshots/code_gui_forecast.png", 
        "Figura 4.1: Código del modelo predictivo y proyección de regresión lineal en interfaz.py."
    )
    add_paragraph_normal(doc,
        "Líneas 1625–1690: El bloque realiza la extracción histórica agrupada por día (`GROUP BY v.fecha`). "
        "En caso de haber datos, calcula secuencialmente sum_x, sum_y, sum_xx y sum_xy para despejar la pendiente 'm' "
        "y el intercepto 'b'. Luego genera de manera iterativa los 7 días proyectados a futuro, calculando su día "
        "de la semana en español e insertándolos en el control Treeview de la GUI."
    )

    doc.add_page_break()

    # --- SECCIÓN 5: INTEGRACIÓN CON LA INTERFAZ DE USUARIO ---
    add_heading_styled(doc, "5. Integración y Visualización en la Interfaz Gráfica (interfaz.py)", level=1)
    add_image_centered(
        doc, 
        "assets/screenshots/code_gui_import.png", 
        "Figura 5.1: Código correspondiente a la función de importación manual en interfaz.py."
    )
    add_paragraph_normal(doc, 
        "Líneas 1696–1755: Desglose operativo de la interacción gráfica para la carga:\n"
        "1. Selección: Se invoca `filedialog.askopenfilename` permitiendo al usuario buscar cualquier archivo CSV o Excel local.\n"
        "2. Modal de Progreso: Se crea una ventana secundaria `CTkToplevel` con una barra de progreso indefinida. El método `grab_set()` bloquea la interacción con la ventana principal para evitar clics concurrentes.\n"
        "3. Hilos de Ejecución (Threading): El proceso ETL se ejecuta en un hilo de background (`threading.Thread`) para evitar congelar la interfaz gráfica principal.\n"
        "4. Callbacks: El hilo secundario usa `self.after(0, success_callback)` para delegar el cierre del modal y la actualización de los datos de vuelta en el hilo principal de Tkinter."
    )

    # --- SECCIÓN 6: VISTA DESDE LA APLICACIÓN ---
    add_heading_styled(doc, "6. Cómo se visualiza el Sistema", level=1)
    add_paragraph_normal(doc, 
        "El usuario inicia el proceso haciendo clic en el botón 'Cargar CSV' en el encabezado. El flujo visual continúa "
        "con el modal de progreso asíncrono y finaliza actualizando las métricas y habilitando la consulta del "
        "modelo predictivo de regresión lineal en el panel de control de forma inmediata."
    )
    
    add_image_centered(
        doc, 
        "assets/screenshots/vista_dashboard.png", 
        "Figura 6.1: Módulo Dashboard que se actualiza automáticamente tras completar la carga del archivo."
    )

    # Guardar Documento
    output_filename = "Reporte_Carga_Datos.docx"
    doc.save(output_filename)
    print(f"\n[+] ¡Documento de Word generado/actualizado exitosamente: {output_filename}!")

if __name__ == "__main__":
    main()
