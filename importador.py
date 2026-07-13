import os
import time
import datetime
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, Date, Time, ForeignKey, text, Text
)
from sqlalchemy.orm import declarative_base
import pymysql

# 1. Cargar configuración desde el archivo .env
load_dotenv()

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_USER = os.getenv("DB_USER", "cz")
DB_PASSWORD = os.getenv("DB_PASSWORD", "123456")
DB_NAME = os.getenv("DB_NAME", "tiendaPanDulce")
CSV_FILE_PATH = os.getenv("CSV_FILE_PATH", "datostiendas.csv")

# Configuración del ETL:
# - True: Importa los 296,000 registros históricos de ventas (ventas del CSV de origen).
# - False: Limpia e importa los catálogos base (Productos, Clientes, Categorías) pero deja el sistema limpio (sin ventas ni ingresos históricos).
LOAD_HISTORICAL_SALES = True

def bulk_insert_fast(table_name, columns, payload, engine, chunk_size=3000):
    if not payload:
        return
    col_list = ", ".join(columns)
    for i in range(0, len(payload), chunk_size):
        chunk = payload[i:i+chunk_size]
        values_clauses = []
        params = {}
        for idx, row in enumerate(chunk):
            row_placeholders = []
            for col in columns:
                param_name = f"{col}_{idx}"
                row_placeholders.append(f":{param_name}")
                params[param_name] = row[col]
            values_clauses.append(f"({', '.join(row_placeholders)})")
        
        full_query = f"INSERT INTO {table_name} ({col_list}) VALUES " + ", ".join(values_clauses)
        with engine.begin() as connection:
            connection.execute(text(full_query), params)

# 2. Conectar a MySQL y crear la Base de Datos si no existe
print(f"[*] Conectando a MySQL en {DB_HOST}:{DB_PORT}...")
try:
    connection_mysql = pymysql.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        port=int(DB_PORT)
    )
    with connection_mysql.cursor() as cursor:
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
    connection_mysql.commit()
    connection_mysql.close()
    print(f"[+] Base de datos '{DB_NAME}' lista o creada.")
except Exception as e:
    print(f"[!] Error crítico al conectar o crear la base de datos: {e}")
    exit(1)

# 3. Configurar SQLAlchemy
DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DATABASE_URL, echo=False)
Base = declarative_base()

# =====================================================================
# 4. Definición de Modelos (de acuerdo al diagrama físico de 10 tablas)
# =====================================================================

class Sexo(Base):
    __tablename__ = 'sexo'
    id_sexo = Column(String(20), primary_key=True)
    nombre = Column(String(20), nullable=False)

class Cliente(Base):
    __tablename__ = 'cliente'
    id_cliente = Column(String(20), primary_key=True)
    nombre = Column(String(50), nullable=False)
    apellido = Column(String(50), nullable=True)
    dni = Column(String(15), nullable=True)
    telefono = Column(String(20), nullable=True)
    edad = Column(Integer, nullable=True)
    id_sexo = Column(String(20), ForeignKey('sexo.id_sexo'), nullable=True)

class UnidadMedida(Base):
    __tablename__ = 'unidad_medida'
    id_unidad_medida = Column(String(20), primary_key=True)
    nombre = Column(String(50), nullable=False)
    abreviatura = Column(String(10), nullable=False)

class Categoria(Base):
    __tablename__ = 'categoria'
    id_categoria = Column(String(20), primary_key=True)
    nombre = Column(String(50), nullable=False)
    descripcion = Column(Text, nullable=True)

class Producto(Base):
    __tablename__ = 'producto'
    id_producto = Column(String(20), primary_key=True)
    sku = Column(String(30), nullable=True)
    nombre = Column(String(100), nullable=False)
    descripcion = Column(Text, nullable=True)
    precio_unitario = Column(Float, nullable=False)
    stock = Column(Float, default=100.0)
    fecha_caducidad = Column(Date, nullable=True)
    id_categoria = Column(String(20), ForeignKey('categoria.id_categoria'), nullable=False)
    id_unidad_medida = Column(String(20), ForeignKey('unidad_medida.id_unidad_medida'), nullable=False)

class Venta(Base):
    __tablename__ = 'venta'
    id_venta = Column(String(20), primary_key=True)
    fecha = Column(Date, nullable=False)
    hora = Column(Time, nullable=False)
    id_cliente = Column(String(20), ForeignKey('cliente.id_cliente'), nullable=False)

class Pago(Base):
    __tablename__ = 'pago'
    id_pago = Column(String(20), primary_key=True)
    monto_pago = Column(Float, nullable=False)

class TipoPago(Base):
    __tablename__ = 'tipo_pago'
    id_tipo_pago = Column(String(20), primary_key=True)
    nombre = Column(String(50), nullable=False)

class MetodoPago(Base):
    __tablename__ = 'metodo_pago'
    id_venta = Column(String(20), ForeignKey('venta.id_venta'), primary_key=True)
    id_pago = Column(String(20), ForeignKey('pago.id_pago'), primary_key=True)
    id_transferencia = Column(String(20), nullable=True)
    id_tipo_pago = Column(String(20), ForeignKey('tipo_pago.id_tipo_pago'), nullable=False)

class DetalleVenta(Base):
    __tablename__ = 'detalle_venta'
    id_venta = Column(String(20), ForeignKey('venta.id_venta'), primary_key=True)
    id_producto = Column(String(20), ForeignKey('producto.id_producto'), primary_key=True)
    cantidad = Column(Float, nullable=False)
    precio_unitario_venta = Column(Float, nullable=False)

# Crear tablas en el orden correcto
print("[*] Creando estructura de 10 tablas según el diagrama físico...")
Base.metadata.create_all(engine)
print("[+] Estructura de base de datos verificada/creada exitosamente.")

# =====================================================================
# 5. Proceso de Carga y Limpieza (ETL)
# =====================================================================

def mapear_y_estandarizar_columnas(df):
    # Diccionario de sinónimos para mapear columnas en español o inglés a las columnas estándar del ETL
    mapa_sinonimos = {
        'Transaction_ID': ['transaction_id', 'id_transaccion', 'id transaccion', 'id_venta', 'id venta', 'idventa', 'transaction id', 'id_transacción', 'id transacción', 'transaccion_id', 'transacción_id', 'id de transacción', 'id de transaccion'],
        'Customer_ID': ['customer_id', 'id_cliente', 'id cliente', 'idcliente', 'customer id', 'cliente_id', 'cliente id'],
        'products': ['products', 'producto', 'productos', 'product', 'product_name', 'nombre_producto', 'nombre producto', 'items', 'articulos', 'artículos'],
        'Payment_Method': ['payment_method', 'metodo_pago', 'metodo de pago', 'método de pago', 'payment method', 'tipo_pago', 'tipo de pago', 'forma_pago', 'forma de pago'],
        'Product_Category': ['product_category', 'categoria', 'categoría', 'product category', 'categoria_producto', 'categoría de producto', 'rubro'],
        'Amount': ['amount', 'monto', 'precio', 'precio_unitario', 'precio unitario', 'unit_price', 'unit price', 'monto_unitario', 'monto unitario'],
        'Total_Amount': ['total_amount', 'monto_total', 'monto total', 'total amount', 'total', 'monto total pagado'],
        'Total_Purchases': ['total_purchases', 'cantidad', 'total_compras', 'total compras', 'compras', 'compras_totales', 'compras totales', 'quantity', 'qty', 'total purchases', 'unidades'],
        'Date': ['date', 'fecha', 'fecha_venta', 'fecha venta'],
        'Time': ['time', 'hora', 'hora_venta', 'hora venta'],
        'Gender': ['gender', 'genero', 'género', 'sexo'],
        'Name': ['name', 'nombre', 'cliente', 'nombre_cliente', 'nombre cliente'],
        'Phone': ['phone', 'telefono', 'teléfono', 'celular', 'telefono_cliente', 'teléfono cliente'],
        'Age': ['age', 'edad'],
        'Product_Brand': ['product_brand', 'marca', 'brand', 'product brand', 'marca_producto', 'marca producto'],
        'Product_Type': ['product_type', 'tipo', 'type', 'product type', 'tipo_producto', 'tipo producto']
    }
    
    # Normalizar nombres de columnas del df original a minúsculas y sin espacios adicionales
    df_cols = {str(c).strip().lower(): c for c in df.columns}
    
    rename_dict = {}
    for col_std, sinonimos in mapa_sinonimos.items():
        for sin in sinonimos:
            sin_norm = sin.strip().lower()
            if sin_norm in df_cols:
                rename_dict[df_cols[sin_norm]] = col_std
                break
                
    # Renombrar columnas
    df = df.rename(columns=rename_dict)
    return df

def limpiar_id(val):
    if pd.isna(val):
        return ""
    try:
        return str(int(float(val)))
    except:
        return str(val).strip()

def limpiar_telefono(val):
    if pd.isna(val):
        return None
    try:
        return str(int(float(val)))
    except:
        return str(val).strip()

def limpiar_edad(val):
    if pd.isna(val):
        return None
    try:
        return int(float(val))
    except:
        return None

def seleccion_de_columnas(df):
    # Conservar solo las columnas necesarias para evitar errores en la bd y sobreuso de ram.
    columnas_necesarias = [
        'Transaction_ID', 'Customer_ID', 'products', 'Payment_Method', 
        'Product_Category', 'Amount', 'Total_Amount', 'Total_Purchases', 
        'Date', 'Time', 'Gender', 'Name', 'Phone', 'Age', 'Product_Brand', 'Product_Type'
    ]
    # Asegurar que todas las columnas necesarias existan en el df, si no, crearlas con NaN/None
    for col in columnas_necesarias:
        if col not in df.columns:
            df[col] = None
    return df[columnas_necesarias].copy()

def tratamiento_de_nulos(df):
    # Eliminar Filas que no tengan datos obligatorios.
    return df.dropna(subset=[
        'Transaction_ID', 'Customer_ID', 'products', 
        'Payment_Method', 'Product_Category', 
        'Amount', 'Total_Amount', 'Total_Purchases'
    ])

def formateo_de_nulos(df):
    # Estandarizar fechas y horas a formato MySQL y eliminar las corruptas.
    df = df.copy()
    
    # Conversión de fecha robusta
    df['parsed_date'] = pd.to_datetime(df['Date'], errors='coerce').dt.date
    
    # Conversión de hora robusta
    def a_hora(val):
        if pd.isna(val):
            return None
        if isinstance(val, datetime.time):
            return val
        if isinstance(val, datetime.datetime):
            return val.time()
        val_str = str(val).strip()
        for fmt in ('%H:%M:%S', '%H:%M', '%I:%M:%S %p', '%I:%M %p'):
            try:
                return datetime.datetime.strptime(val_str, fmt).time()
            except ValueError:
                pass
        try:
            return pd.to_datetime(val_str, errors='coerce').time()
        except:
            return None

    try:
        df['parsed_time'] = pd.to_datetime(df['Time'], format='mixed', errors='coerce').dt.time
    except Exception:
        df['parsed_time'] = df['Time'].apply(a_hora)
        
    mask_nat = df['parsed_time'].isna() & df['Time'].notna()
    if mask_nat.any():
        df.loc[mask_nat, 'parsed_time'] = df.loc[mask_nat, 'Time'].apply(a_hora)
        
    return df.dropna(subset=['parsed_date', 'parsed_time'])

def adaptabilidad(df):
    # Añadir un sufijo -x a las transacciones repetidas en distintos momentos para mantenerlas unicas.
    df_ventas_unicas = df[['Transaction_ID', 'Customer_ID', 'parsed_date', 'parsed_time']].drop_duplicates(subset=['Transaction_ID', 'parsed_date', 'parsed_time']).copy()
    df_ventas_unicas['count'] = df_ventas_unicas.groupby('Transaction_ID').cumcount() + 1
    df_ventas_unicas['id_venta'] = df_ventas_unicas.apply(
        lambda r: f"{limpiar_id(r['Transaction_ID'])}-{r['count']}" if r['count'] > 1 else f"{limpiar_id(r['Transaction_ID'])}",
        axis=1
    )
    return df_ventas_unicas

def tratamiento_de_duplicados(df):
    # Sumar cantidades si se compra el mismo producto a la misma hora para no duplicar llaves primarias.
    return df.groupby(['id_venta', 'products']).agg({
        'Total_Purchases': 'sum',
        'Amount': 'first'
    }).reset_index()


def limpiar_y_llenar_db(custom_csv_path=None):
    csv_path = custom_csv_path if custom_csv_path else CSV_FILE_PATH
    # 5.1. Limpiar tablas existentes en orden de dependencia inverso
    print("[*] Limpiando tablas de la base de datos para evitar duplicados...")
    with engine.begin() as connection:
        connection.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        connection.execute(text("TRUNCATE TABLE detalle_venta;"))
        connection.execute(text("TRUNCATE TABLE metodo_pago;"))
        connection.execute(text("TRUNCATE TABLE tipo_pago;"))
        connection.execute(text("TRUNCATE TABLE pago;"))
        connection.execute(text("TRUNCATE TABLE venta;"))
        connection.execute(text("TRUNCATE TABLE producto;"))
        connection.execute(text("TRUNCATE TABLE categoria;"))
        connection.execute(text("TRUNCATE TABLE unidad_medida;"))
        connection.execute(text("TRUNCATE TABLE cliente;"))
        connection.execute(text("TRUNCATE TABLE sexo;"))
        connection.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
    print("[+] Base de datos limpia.")

    # 5.2. Cargar CSV o Excel usando Pandas
    if not os.path.exists(csv_path):
        print(f"[!] Error: El archivo no existe en la ruta especificada: {csv_path}")
        return

    print(f"[*] Cargando y procesando {csv_path} en memoria...")
    start_load = time.time()
    
    if csv_path.lower().endswith(('.xlsx', '.xls')):
        df = pd.read_excel(csv_path)
    else:
        df = pd.read_csv(csv_path)
        
    print(f"[+] Archivo cargado en {time.time() - start_load:.2f} segundos. Registros leídos: {len(df):,}")

    # Estandarizar nombres de columnas (soporte español/inglés)
    df = mapear_y_estandarizar_columnas(df)

    # 1. Selección de Columnas (evita sobreuso de RAM y errores)
    df = seleccion_de_columnas(df)

    # 2. Tratamiento de Nulos (eliminar filas incompletas)
    df = tratamiento_de_nulos(df)
    
    # 3. Formateo de Nulos (estandarizar fechas/horas y eliminar corruptas)
    print("[*] Formateando fechas, horas y textos...")
    original_len = len(df)
    df = formateo_de_nulos(df)
    if len(df) < original_len:
        print(f"[!] Se omitieron {original_len - len(df):,} filas con fechas u horas corruptas.")
        
    # 5. Adaptabilidad (añadir sufijo -x si hay Transaction_ID repetido a diferente hora)
    print("[*] Generando identificadores únicos de venta considerando fecha y hora...")
    df_ventas_unicas = adaptabilidad(df)
    
    # Mapear el id_venta de vuelta al DataFrame principal
    df = df.merge(
        df_ventas_unicas[['Transaction_ID', 'parsed_date', 'parsed_time', 'id_venta']],
        on=['Transaction_ID', 'parsed_date', 'parsed_time'],
        how='left'
    )
    
    # Función auxiliar para separar nombre y apellido
    def separar_nombre_apellido(name_str):
        if pd.isna(name_str):
            return "Sin", "Nombre"
        partes = str(name_str).strip().split(' ', 1)
        if len(partes) == 2:
            return partes[0], partes[1]
        return partes[0], ""

    # =================================================================
    # 5.4. Inserción de: Sexo
    # =================================================================
    print("[*] Importando Géneros/Sexo...")
    genders = df['Gender'].dropna().unique()
    sexos_payload = [{'id_sexo': str(g), 'nombre': str(g)} for g in genders]
    
    with engine.begin() as connection:
        connection.execute(Sexo.__table__.insert(), sexos_payload)

    # =================================================================
    # 5.5. Inserción de: UnidadMedida
    # =================================================================
    print("[*] Importando Unidades de Medida...")
    unidades_payload = [{
        'id_unidad_medida': 'UN',
        'nombre': 'Unidad',
        'abreviatura': 'Und'
    }]
    with engine.begin() as connection:
        connection.execute(UnidadMedida.__table__.insert(), unidades_payload)

    # =================================================================
    # 5.6. Inserción de: Categoria
    # =================================================================
    print("[*] Importando Categorías...")
    categorias_unicas = df['Product_Category'].dropna().unique()
    categorias_payload = []
    mapa_categorias = {}
    for idx, cat_name in enumerate(categorias_unicas, 1):
        cat_id = f"CAT-{idx}"
        categorias_payload.append({
            'id_categoria': cat_id,
            'nombre': str(cat_name),
            'descripcion': f"Categoria de {cat_name}"
        })
        mapa_categorias[cat_name] = cat_id
        
    with engine.begin() as connection:
        connection.execute(Categoria.__table__.insert(), categorias_payload)

    # =================================================================
    # 5.7. Inserción de: TipoPago
    # =================================================================
    print("[*] Importando Tipos de Pago...")
    # Estandarizar/mapear los métodos de pago a Efectivo, Yape, PLIN
    def mapear_pago(val):
        val_str = str(val).strip()
        if val_str == "Cash":
            return "Efectivo"
        elif val_str == "Debit Card":
            return "PLIN"
        elif val_str == "Credit Card":
            return "Tarjeta"
        else:  # PayPal
            return "Yape"

    df['Payment_Method_Mapped'] = df['Payment_Method'].apply(mapear_pago)
    tipos_pago_unicos = df['Payment_Method_Mapped'].dropna().unique()
    tipos_pago_payload = []
    mapa_tipos_pago = {}
    for idx, method_name in enumerate(tipos_pago_unicos, 1):
        tp_id = f"TP-{idx}"
        tipos_pago_payload.append({
            'id_tipo_pago': tp_id,
            'nombre': str(method_name)
        })
        mapa_tipos_pago[method_name] = tp_id
        
    with engine.begin() as connection:
        connection.execute(TipoPago.__table__.insert(), tipos_pago_payload)

    # =================================================================
    # 5.8. Inserción de: Clientes
    # =================================================================
    print("[*] Procesando y deduplicando Clientes...")
    df_clientes = df[['Customer_ID', 'Name', 'Phone', 'Gender', 'Age']].drop_duplicates(subset=['Customer_ID'])
    
    # Procesamiento vectorizado ultra rápido para evitar iterrows()
    names = df_clientes['Name'].fillna("").values
    split_names = [separar_nombre_apellido(n) for n in names]
    nombres = [sn[0] for sn in split_names]
    apellidos = [sn[1] for sn in split_names]
    
    customer_ids = df_clientes['Customer_ID'].apply(limpiar_id).values
    phones = df_clientes['Phone'].apply(limpiar_telefono).values
    ages = df_clientes['Age'].apply(limpiar_edad).values
    genders = df_clientes['Gender'].apply(lambda x: str(x) if not pd.isna(x) else None).values
    
    clientes_payload = [{
        'id_cliente': str(cid),
        'nombre': str(nom) if (nom is not None and not pd.isna(nom)) else None,
        'apellido': str(ape) if (ape is not None and not pd.isna(ape)) else None,
        'dni': None,
        'telefono': str(tel) if (tel is not None and not pd.isna(tel)) else None,
        'edad': int(age) if (age is not None and not pd.isna(age)) else None,
        'id_sexo': str(gen) if (gen is not None and not pd.isna(gen)) else None
    } for cid, nom, ape, tel, age, gen in zip(customer_ids, nombres, apellidos, phones, ages, genders)]
        
    print(f"[*] Insertando {len(clientes_payload):,} clientes únicos (Inserción Veloz)...")
    bulk_insert_fast('cliente', ['id_cliente', 'nombre', 'apellido', 'dni', 'telefono', 'edad', 'id_sexo'], clientes_payload, engine)

    # =================================================================
    # 5.9. Inserción de: Productos
    # =================================================================
    print("[*] Procesando y deduplicando Productos...")
    df_productos = df[['products', 'Product_Category', 'Amount', 'Product_Brand', 'Product_Type']].drop_duplicates(subset=['products'])
    
    productos_payload = []
    mapa_productos = {}
    for idx, row in enumerate(df_productos.itertuples(), 1):
        prod_id = f"PROD-{idx:04d}"
        cat_id = mapa_categorias.get(row.Product_Category)
        marca = str(row.Product_Brand) if not pd.isna(row.Product_Brand) else ""
        tipo = str(row.Product_Type) if not pd.isna(row.Product_Type) else ""
        desc_completa = f"Marca: {marca}, Tipo: {tipo}".strip()
        
        productos_payload.append({
            'id_producto': prod_id,
            'sku': f"SKU-{idx:04d}",
            'nombre': str(row.products),
            'descripcion': desc_completa,
            'precio_unitario': float(row.Amount) if not pd.isna(row.Amount) else 0.0,
            'stock': 100.0,
            'fecha_caducidad': None,
            'id_categoria': cat_id,
            'id_unidad_medida': 'UN'
        })
        mapa_productos[row.products] = prod_id
        
    print(f"[*] Insertando {len(productos_payload):,} productos únicos (Inserción Veloz)...")
    bulk_insert_fast('producto', ['id_producto', 'sku', 'nombre', 'descripcion', 'precio_unitario', 'stock', 'fecha_caducidad', 'id_categoria', 'id_unidad_medida'], productos_payload, engine)

    if LOAD_HISTORICAL_SALES:
        # =================================================================
        # 5.10. Inserción de: Ventas
        # =================================================================
        print("[*] Procesando y deduplicando Ventas...")
        ids = df_ventas_unicas['id_venta'].values
        fechas = df_ventas_unicas['parsed_date'].values
        horas = df_ventas_unicas['parsed_time'].values
        cids = df_ventas_unicas['Customer_ID'].apply(limpiar_id).values
        
        ventas_payload = [{
            'id_venta': str(vid),
            'fecha': fec,
            'hora': hor,
            'id_cliente': str(cid)
        } for vid, fec, hor, cid in zip(ids, fechas, horas, cids)]
            
        print(f"[*] Insertando {len(ventas_payload):,} ventas (Inserción Veloz)...")
        bulk_insert_fast('venta', ['id_venta', 'fecha', 'hora', 'id_cliente'], ventas_payload, engine)

        # =================================================================
        # 5.11. Inserción de: Pago
        # =================================================================
        print("[*] Procesando Pagos...")
        df_pagos = df[['id_venta', 'Total_Amount']].drop_duplicates(subset=['id_venta'])
        
        vids = df_pagos['id_venta'].values
        amounts = df_pagos['Total_Amount'].fillna(0.0).astype(float).values
        pagos_payload = [{
            'id_pago': f"PAG-{vid}",
            'monto_pago': float(amt)
        } for vid, amt in zip(vids, amounts)]
            
        print(f"[*] Insertando {len(pagos_payload):,} pagos (Inserción Veloz)...")
        bulk_insert_fast('pago', ['id_pago', 'monto_pago'], pagos_payload, engine)

        # =================================================================
        # 5.12. Inserción de: MetodoPago
        # =================================================================
        print("[*] Procesando Metodos de Pago asociados...")
        df_metodo_pago = df[['id_venta', 'Payment_Method_Mapped']].drop_duplicates(subset=['id_venta'])
        
        vids_mp = df_metodo_pago['id_venta'].values
        p_methods = df_metodo_pago['Payment_Method_Mapped'].values
        mapped_types = [mapa_tipos_pago.get(pm) for pm in p_methods]
        metodo_pago_payload = [{
            'id_venta': str(vid),
            'id_pago': f"PAG-{vid}",
            'id_transferencia': f"TX-{vid}",
            'id_tipo_pago': str(tid) if tid is not None else None
        } for vid, tid in zip(vids_mp, mapped_types)]
            
        print(f"[*] Insertando {len(metodo_pago_payload):,} conexiones de pago (Inserción Veloz)...")
        bulk_insert_fast('metodo_pago', ['id_venta', 'id_pago', 'id_transferencia', 'id_tipo_pago'], metodo_pago_payload, engine)

        # =================================================================
        # 5.13. Inserción de: DetalleVenta (Tratamiento de Duplicados)
        # =================================================================
        print("[*] Procesando y agrupando Detalles de Ventas (Tratamiento de Duplicados)...")
        df_detalles = tratamiento_de_duplicados(df)

        vids_d = df_detalles['id_venta'].values
        prods = df_detalles['products'].values
        mapped_prods = [mapa_productos.get(p) for p in prods]
        qtys = df_detalles['Total_Purchases'].astype(float).values
        prices = df_detalles['Amount'].astype(float).values
        
        detalles_payload = [{
            'id_venta': str(vid),
            'id_producto': str(pid),
            'cantidad': float(qty),
            'precio_unitario_venta': float(pri)
        } for vid, pid, qty, pri in zip(vids_d, mapped_prods, qtys, prices)]
            
        print(f"[*] Insertando {len(detalles_payload):,} registros de detalles de venta (Inserción Veloz)...")
        bulk_insert_fast('detalle_venta', ['id_venta', 'id_producto', 'cantidad', 'precio_unitario_venta'], detalles_payload, engine)
    else:
        print("[+] Modo de base de datos limpia activado. Los históricos de ventas no han sido cargados.")

    print("[+] ¡Proceso ETL completado con éxito!")


if __name__ == "__main__":
    start_total = time.time()
    limpiar_y_llenar_db()
    print(f"\n[+] Tiempo total de ejecución del ETL: {time.time() - start_total:.2f} segundos.")
