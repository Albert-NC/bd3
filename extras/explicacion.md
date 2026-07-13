# Documentación Técnica del Sistema ETL (10 Tablas)

Este documento contiene la explicación del funcionamiento del sistema de importación masiva de datos a la base de datos `tiendaPanDulce`, incluyendo el diagrama de flujo y el seudocódigo de la lógica.

---

## 1. Diagrama de Flujo (Flowchart)

El siguiente diagrama detalla de forma visual la secuencia de pasos que realiza el importador:

```mermaid
graph TD
    A[Inicio] --> B[Cargar variables de entorno .env]
    B --> C[Conectar a MySQL vía PyMySQL]
    C --> D[Crear base de datos tiendaPanDulce si no existe]
    D --> E[Inicializar motor SQLAlchemy]
    E --> F[Crear 10 tablas según modelo físico si no existen]
    F --> G[Truncar tablas existentes en orden de dependencia inverso]
    G --> H[Leer archivo datostiendas.csv con Pandas]
    H --> I[Limpiar nulos en columnas principales]
    I --> J[Formatear columnas de fecha y hora]
    J --> K[Omitir registros con fechas u horas corruptas]
    
    K --> L[Importar Tablas Primarias: sexo, unidad_medida, categoria, tipo_pago]
    L --> M[Deduplicar e Importar Clientes y Productos]
    M --> N[Deduplicar e Importar Ventas y Pagos]
    N --> O[Relacionar e Importar Metodos de Pago]
    O --> P[Agrupar Detalles de Venta duplicados sumando cantidad]
    P --> Q[Importar Detalles de Ventas en Chunks de 10k]
    
    Q --> R[Mostrar tiempo total y finalizar]
    R --> S[Fin]
```

### Código PlantUML del Diagrama de Flujo (para compilar a Imagen)
Puedes copiar y compilar este código en PlantUML para obtener la imagen del flujo:

```plantuml
@startuml
skinparam ActivityBackgroundColor #FEFEFE
skinparam ActivityBorderColor #333333
skinparam StartConfirmcolor #Green
skinparam EndConfirmcolor #Red

start
:Cargar variables de entorno (.env);
:Conectar a MySQL vía PyMySQL;
:Crear base de datos 'tiendaPanDulce' si no existe;
:Inicializar motor SQLAlchemy;
:Crear 10 tablas del esquema físico si no existen;
:Truncar tablas existentes (limpieza de duplicados);
:Leer archivo CSV usando Pandas;
:Filtrar filas con valores nulos fundamentales;
:Convertir y formatear columnas de fecha y hora;
:Eliminar registros con fechas/horas corruptas (NaT);
:Insertar catálogos base (sexo, unidad_medida, categoria, tipo_pago);
:Deduplicar e insertar Clientes y Productos;
:Deduplicar e insertar Ventas, Pagos y Metodos de Pago;
:Agrupar y sumar cantidades de detalles duplicados;
:Insertar detalles de venta en lotes (chunks de 10k);
:Mostrar tiempo total de ejecución;
stop
@enduml
```

---

## 2. Seudocódigo del Algoritmo

Este seudocódigo representa la lógica estructurada implementada en Python para llevar a cabo la importación:

```text
ALGORITMO ImportarDatosCSV
    // Fase 1: Inicialización
    LEER archivo_configuracion (.env)
    DB_HOST <- leer_env("DB_HOST")
    DB_PORT <- leer_env("DB_PORT")
    DB_USER <- leer_env("DB_USER")
    DB_PASSWORD <- leer_env("DB_PASSWORD")
    DB_NAME <- leer_env("DB_NAME")
    CSV_FILE_PATH <- leer_env("CSV_FILE_PATH")

    CONECTAR a Servidor MySQL(DB_HOST, DB_USER, DB_PASSWORD, DB_PORT)
    EJECUTAR "CREATE DATABASE IF NOT EXISTS " + DB_NAME
    CERRAR conexión de control

    INICIALIZAR motor_SQLAlchemy(DATABASE_URL)
    CREAR_TABLAS_SI_NO_EXISTEN(Base.metadata)

    // Fase 2: Limpieza previa
    DESACTIVAR restricciones_foreign_keys()
    VACIAR_TABLA(detalle_venta, metodo_pago, tipo_pago, pago, venta, producto, categoria, unidad_medida, cliente, sexo)
    ACTIVAR restricciones_foreign_keys()

    // Fase 3: Lectura y formateo del archivo plano
    SI NO EXISTE(CSV_FILE_PATH) ENTONCES
        ESCRIBIR "Error: El archivo no existe"
        FINALIZAR
    FIN SI

    df <- LEER_CSV(CSV_FILE_PATH)
    ELIMINAR_FILAS_NULAS(df, ['Transaction_ID', 'Customer_ID', 'products', 'Payment_Method', 'Product_Category'])
    
    df['parsed_date'] <- CONVERTIR_A_DATE(df['Date'])
    df['parsed_time'] <- CONVERTIR_A_TIME(df['Time'])
    ELIMINAR_FILAS_NAT(df, ['parsed_date', 'parsed_time'])

    // Fase 4: Ingesta de Catálogos (Tablas Maestras)
    sexos_unicos <- OBTENER_UNICOS(df['Gender'])
    INSERTAR EN sexo(id_sexo, nombre) VALORES sexos_unicos

    INSERTAR EN unidad_medida(id_unidad_medida, nombre, abreviatura) VALORES ('UN', 'Unidad', 'Und')

    categorias_unicas <- OBTENER_UNICOS(df['Product_Category'])
    PARA CADA cat EN categorias_unicas CON INDICE i
        id_cat <- "CAT-" + i
        INSERTAR EN categoria(id_categoria, nombre, descripcion) VALORES (id_cat, cat, "Categoria de " + cat)
        GUARDAR_EN_MAPA(mapa_categorias, cat, id_cat)
    FIN PARA

    pagos_unicos <- OBTENER_UNICOS(df['Payment_Method'])
    PARA CADA pago EN pagos_unicos CON INDICE i
        id_tp <- "TP-" + i
        INSERTAR EN tipo_pago(id_tipo_pago, nombre) VALORES (id_tp, pago)
        GUARDAR_EN_MAPA(mapa_tipos_pago, pago, id_tp)
    FIN PARA

    // Fase 5: Ingesta de Clientes y Productos
    df_clientes <- DEDUPLICAR_POR(df, 'Customer_ID')
    PARA CADA fila EN df_clientes
        nom, ape <- DIVIDIR_POR_ESPACIO(fila['Name'])
        AGREGAR A lista_clientes({
            id_cliente: fila['Customer_ID'],
            nombre: nom,
            apellido: ape,
            telefono: fila['Phone'],
            edad: fila['Age'],
            id_sexo: fila['Gender']
        })
    FIN PARA
    INSERTAR_EN_LOTES(cliente, lista_clientes, chunk_size=10000)

    df_productos <- DEDUPLICAR_POR(df, 'products')
    PARA CADA fila EN df_productos CON INDICE i
        id_prod <- "PROD-" + i
        desc <- "Marca: " + fila['Product_Brand'] + ", Tipo: " + fila['Product_Type']
        id_cat <- OBTENER_MAPA(mapa_categorias, fila['Product_Category'])
        AGREGAR A lista_productos({
            id_producto: id_prod,
            sku: "SKU-" + i,
            nombre: fila['products'],
            descripcion: desc,
            precio_unitario: fila['Amount'],
            stock: 100.0,
            id_categoria: id_cat,
            id_unidad_medida: 'UN'
        })
        GUARDAR_EN_MAPA(mapa_productos, fila['products'], id_prod)
    FIN PARA
    INSERTAR(producto, lista_productos)

    // Fase 6: Ingesta de Operaciones (Ventas y Pagos)
    df_ventas <- DEDUPLICAR_POR(df, 'Transaction_ID')
    PARA CADA fila EN df_ventas
        AGREGAR A lista_ventas({
            id_venta: fila['Transaction_ID'],
            fecha: fila['parsed_date'],
            hora: fila['parsed_time'],
            id_cliente: fila['Customer_ID']
        })
        AGREGAR A lista_pagos({
            id_pago: "PAG-" + fila['Transaction_ID'],
            monto_pago: fila['Total_Amount']
        })
        id_tp <- OBTENER_MAPA(mapa_tipos_pago, fila['Payment_Method'])
        AGREGAR A lista_metodos_pago({
            id_venta: fila['Transaction_ID'],
            id_pago: "PAG-" + fila['Transaction_ID'],
            id_transferencia: "TX-" + fila['Transaction_ID'],
            id_tipo_pago: id_tp
        })
    FIN PARA
    INSERTAR_EN_LOTES(venta, lista_ventas, chunk_size=10000)
    INSERTAR_EN_LOTES(pago, lista_pagos, chunk_size=10000)
    INSERTAR_EN_LOTES(metodo_pago, lista_metodos_pago, chunk_size=10000)

    // Fase 7: Ingesta de Detalles (Resolución de claves compuestas)
    df_detalles <- AGRUPAR_POR(df, ['Transaction_ID', 'products']) 
                   AGREGAR(cantidad = SUM(Total_Purchases), precio = FIRST(Amount))
    
    PARA CADA fila EN df_detalles
        id_prod <- OBTENER_MAPA(mapa_productos, fila['products'])
        AGREGAR A lista_detalles({
            id_venta: fila['Transaction_ID'],
            id_producto: id_prod,
            cantidad: fila['cantidad'],
            precio_unitario_venta: fila['precio']
        })
    FIN PARA
    INSERTAR_EN_LOTES(detalle_venta, lista_detalles, chunk_size=10000)

    ESCRIBIR "ETL completado con éxito."
FIN ALGORITMO
```

---

## 3. Código PlantUML (para generar diagrama de entidad-relación en imagen)

Puedes copiar este bloque y pegarlo en cualquier visor de PlantUML (como [PlantText](https://www.planttext.com/) o la extensión de VS Code) para compilarlo y generar el diagrama físico en formato PNG/SVG:

```plantuml
@startuml
skinparam linetype ortho
skinparam roundcorner 5

entity "sexo" {
  * id_sexo : VARCHAR(20) [PK]
  --
  nombre : VARCHAR(20)
}

entity "cliente" {
  * id_cliente : VARCHAR(20) [PK]
  --
  nombre : VARCHAR(50)
  apellido : VARCHAR(50)
  dni : VARCHAR(15)
  telefono : VARCHAR(20)
  edad : INT
  id_sexo : VARCHAR(20) [FK]
}

entity "unidad_medida" {
  * id_unidad_medida : VARCHAR(20) [PK]
  --
  nombre : VARCHAR(50)
  abreviatura : VARCHAR(10)
}

entity "categoria" {
  * id_categoria : VARCHAR(20) [PK]
  --
  nombre : VARCHAR(50)
  descripcion : TEXT
}

entity "producto" {
  * id_producto : VARCHAR(20) [PK]
  --
  sku : VARCHAR(30)
  nombre : VARCHAR(100)
  descripcion : TEXT
  precio_unitario : FLOAT
  stock : FLOAT
  fecha_caducidad : DATE
  id_categoria : VARCHAR(20) [FK]
  id_unidad_medida : VARCHAR(20) [FK]
}

entity "pago" {
  * id_pago : VARCHAR(20) [PK]
  --
  monto_pago : FLOAT
}

entity "tipo_pago" {
  * id_tipo_pago : VARCHAR(20) [PK]
  --
  nombre : VARCHAR(50)
}

entity "venta" {
  * id_venta : VARCHAR(20) [PK]
  --
  fecha : DATE
  hora : TIME
  id_cliente : VARCHAR(20) [FK]
}

entity "metodo_pago" {
  * id_venta : VARCHAR(20) [PK, FK]
  * id_pago : VARCHAR(20) [PK, FK]
  --
  id_transferencia : VARCHAR(20)
  id_tipo_pago : VARCHAR(20) [FK]
}

entity "detalle_venta" {
  * id_venta : VARCHAR(20) [PK, FK]
  * id_producto : VARCHAR(20) [PK, FK]
  --
  cantidad : FLOAT
  precio_unitario_venta : FLOAT
}

sexo ||--o{ cliente : "id_sexo"
cliente ||--o{ venta : "id_cliente"
unidad_medida ||--o{ producto : "id_unidad_medida"
categoria ||--o{ producto : "id_categoria"
venta ||--o{ detalle_venta : "id_venta"
producto ||--o{ detalle_venta : "id_producto"
venta ||--o{ metodo_pago : "id_venta"
pago ||--o{ metodo_pago : "id_pago"
tipo_pago ||--o{ metodo_pago : "id_tipo_pago"

@enduml
```

---

## 4. Diagrama de Bloques Estilo Pipeline ETL (PlantUML)

Este es un diagrama conceptual estilo pipeline que divide el proceso del script en las tres fases clásicas de la ingeniería de datos: **Extract (Extracción)**, **Transform (Transformación)** y **Load (Carga)**.

```plantuml
@startuml
skinparam handwritten false
skinparam roundcorner 10
skinparam linetype ortho

package "EXTRACT (Extracción)" #LightBlue {
  [datostiendas.csv] --> [Pandas Read CSV] : "Carga en memoria"
  [.env] --> [Configuración DB] : "Carga de Parámetros"
}

package "TRANSFORM (Transformación)" #LightYellow {
  [Pandas Read CSV] --> [Limpieza de Datos] : "Eliminar Nulos / NaT"
  [Limpieza de Datos] --> [Formateo Estructura] : "Fecha (YYYY-MM-DD)\nHora (HH:MM:SS)"
  [Formateo Estructura] --> [Deduplicación & Agrupación] : "1. Split Nombres Clientes\n2. Consolidar Detalles\n(Sumar cantidad/subtotal)"
}

package "LOAD (Carga Masiva)" #LightGreen {
  [Deduplicación & Agrupación] --> [Bulk Ingest (Lotes de 10k)] : "SQLAlchemy Core Engine"
  [Configuración DB] --> [Recreación 10 Tablas] : "Base.metadata.create_all()"
  [Recreación 10 Tablas] --> [MySQL / MariaDB (tiendaPanDulce)] : "Esquema Físico FFK"
  [Bulk Ingest (Lotes de 10k)] --> [MySQL / MariaDB (tiendaPanDulce)] : "Inserción en orden jerárquico"
}

@enduml
```


