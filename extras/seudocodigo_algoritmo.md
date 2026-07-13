# Algoritmo en Seudocódigo - Ingesta tiendaPanDulce

Este documento describe la lógica de programación paso a paso implementada en `importador.py` en español.

---

```text
ALGORITMO Ingesta_tiendaPanDulce

    // FASE 1: LEER PARÁMETROS Y CONEXIÓN
    LEER variables de entorno (.env)
    DB_HOST <- OBTENER("DB_HOST", "127.0.0.1")
    DB_PORT <- OBTENER("DB_PORT", "3306")
    DB_USER <- OBTENER("DB_USER", "cz")
    DB_PASSWORD <- OBTENER("DB_PASSWORD", "123456")
    DB_NAME <- OBTENER("DB_NAME", "tiendaPanDulce")
    CSV_FILE_PATH <- OBTENER("CSV_FILE_PATH", "datostiendas.csv")

    // Crear la base de datos si no existe
    CONECTAR a MySQL como administrador
    EJECUTAR "CREATE DATABASE IF NOT EXISTS " + DB_NAME
    CERRAR conexión de administración

    // Inicializar SQLAlchemy
    engine <- CREAR_MOTOR_BD("mysql+pymysql://" + DB_USER + ":" + DB_PASSWORD + "@" + DB_HOST + ":" + DB_PORT + "/" + DB_NAME)
    
    // Crear esquema de tablas si no existen
    EJECUTAR Base.metadata.create_all(engine)

    // FASE 2: LIMPIEZA INICIAL
    DESACTIVAR restricciones de clave foránea (SET FOREIGN_KEY_CHECKS = 0)
    VACIAR TABLAS: detalle_venta, metodo_pago, tipo_pago, pago, venta, producto, categoria, unidad_medida, cliente, sexo
    ACTIVAR restricciones de clave foránea (SET FOREIGN_KEY_CHECKS = 1)

    // FASE 3: EXTRACCIÓN Y LIMPIEZA DE CSV (PANDAS)
    SI NO EXISTE(CSV_FILE_PATH) ENTONCES
        MOSTRAR "El archivo CSV no existe"
        DETENER EJECUCIÓN
    FIN SI

    df <- LEER_CSV(CSV_FILE_PATH)
    ELIMINAR_FILAS_NULAS(df, ['Transaction_ID', 'Customer_ID', 'products', 'Payment_Method', 'Product_Category', 'Amount', 'Total_Amount', 'Total_Purchases'])

    // Formatear Fecha y Hora
    df['parsed_date'] <- CONVERTIR_A_DATE(df['Date'])
    df['parsed_time'] <- CONVERTIR_A_TIME(df['Time'])
    ELIMINAR_FILAS_NAT(df, ['parsed_date', 'parsed_time'])

    // FASE 4: DEDUPLICACIÓN DE TRANSACCIONES POR FECHA/HORA
    // Identificar combinaciones únicas de venta
    df_ventas_unicas <- DEDUPLICAR_POR(df, ['Transaction_ID', 'parsed_date', 'parsed_time'])
    
    // Asignar id_venta único (añadir sufijo -X si hay duplicados de ID a distinta hora)
    df_ventas_unicas['count'] <- CONTAR_OCURRENCIAS_GRUPO(df_ventas_unicas, 'Transaction_ID')
    PARA CADA fila EN df_ventas_unicas
        SI fila['count'] > 1 ENTONCES
            fila['id_venta'] <- CADENA(fila['Transaction_ID']) + "-" + fila['count']
        SINO
            fila['id_venta'] <- CADENA(fila['Transaction_ID'])
        FIN SI
    FIN PARA

    // Cruzar el id_venta de regreso al DataFrame principal
    df <- COMBINAR(df, df_ventas_unicas, en=['Transaction_ID', 'parsed_date', 'parsed_time'])

    // FASE 5: INGESTA DE CATÁLOGOS BASE
    // 5.1. sexo
    genders <- OBTENER_VALORES_UNICOS(df['Gender'])
    INSERTAR EN sexo(id_sexo, nombre) VALORES genders

    // 5.2. unidad_medida
    INSERTAR EN unidad_medida(id_unidad_medida, nombre, abreviatura) VALORES ('UN', 'Unidad', 'Und')

    // 5.3. categoria
    categorias_unicas <- OBTENER_VALORES_UNICOS(df['Product_Category'])
    PARA CADA idx, cat_name EN categorias_unicas
        id_cat <- "CAT-" + idx
        INSERTAR EN categoria(id_categoria, nombre, descripcion) VALORES (id_cat, cat_name, "Categoria de " + cat_name)
        MAPEAR(mapa_categorias, cat_name -> id_cat)
    FIN PARA

    // 5.4. tipo_pago
    tipos_pago_unicos <- OBTENER_VALORES_UNICOS(df['Payment_Method'])
    PARA CADA idx, method_name EN tipos_pago_unicos
        tp_id <- "TP-" + idx
        INSERTAR EN tipo_pago(id_tipo_pago, nombre) VALORES (tp_id, method_name)
        MAPEAR(mapa_tipos_pago, method_name -> tp_id)
    FIN PARA

    // FASE 6: INGESTA DE ENTIDADES (POR LOTES DE 10K)
    // 6.1. cliente
    df_clientes <- DEDUPLICAR_POR(df, 'Customer_ID')
    PARA CADA fila EN df_clientes
        nom, ape <- SEPARAR_POR_ESPACIO(fila['Name'])
        AGREGAR A lista_clientes({
            id_cliente: fila['Customer_ID'],
            nombre: nom,
            apellido: ape,
            telefono: fila['Phone'],
            edad: fila['Age'],
            id_sexo: fila['Gender']
        })
    FIN PARA
    INSERTAR_EN_LOTES(cliente, lista_clientes, tamano_lote=10000)

    // 6.2. producto
    df_productos <- DEDUPLICAR_POR(df, 'products')
    PARA CADA idx, fila EN df_productos
        prod_id <- "PROD-" + FORMATO_PAD(idx, 4)
        id_cat <- OBTENER_MAPA(mapa_categorias, fila['Product_Category'])
        desc <- "Marca: " + fila['Product_Brand'] + ", Tipo: " + fila['Product_Type']
        AGREGAR A lista_productos({
            id_producto: prod_id,
            sku: "SKU-" + FORMATO_PAD(idx, 4),
            nombre: fila['products'],
            descripcion: desc,
            precio_unitario: fila['Amount'],
            stock: 100.0,
            id_categoria: id_cat,
            id_unidad_medida: 'UN'
        })
        MAPEAR(mapa_productos, fila['products'] -> prod_id)
    FIN PARA
    INSERTAR(producto, lista_productos)

    // FASE 7: INGESTA DE OPERACIONES Y RELACIONES
    // 7.1. venta
    PARA CADA fila EN df_ventas_unicas
        AGREGAR A lista_ventas({
            id_venta: fila['id_venta'],
            fecha: fila['parsed_date'],
            hora: fila['parsed_time'],
            id_cliente: fila['Customer_ID']
        })
    FIN PARA
    INSERTAR_EN_LOTES(venta, lista_ventas, tamano_lote=10000)

    // 7.2. pago
    df_pagos <- DEDUPLICAR_POR(df, 'id_venta')
    PARA CADA fila EN df_pagos
        AGREGAR A lista_pagos({
            id_pago: "PAG-" + fila['id_venta'],
            monto_pago: fila['Total_Amount']
        })
    FIN PARA
    INSERTAR_EN_LOTES(pago, lista_pagos, tamano_lote=10000)

    // 7.3. metodo_pago
    df_metodo_pago <- DEDUPLICAR_POR(df, 'id_venta')
    PARA CADA fila EN df_metodo_pago
        id_tp <- OBTENER_MAPA(mapa_tipos_pago, fila['Payment_Method'])
        AGREGAR A lista_metodos_pago({
            id_venta: fila['id_venta'],
            id_pago: "PAG-" + fila['id_venta'],
            id_transferencia: "TX-" + fila['id_venta'],
            id_tipo_pago: id_tp
        })
    FIN PARA
    INSERTAR_EN_LOTES(metodo_pago, lista_metodos_pago, tamano_lote=10000)

    // 7.4. detalle_venta (Agrupando duplicados)
    df_detalles <- AGRUPAR_POR(df, ['id_venta', 'products']) 
                   AGREGAR_AGRUPACION(cantidad = SUM(Total_Purchases), precio = FIRST(Amount))
    PARA CADA fila EN df_detalles
        id_prod <- OBTENER_MAPA(mapa_productos, fila['products'])
        AGREGAR A lista_detalles({
            id_venta: fila['id_venta'],
            id_producto: id_prod,
            cantidad: fila['cantidad'],
            precio_unitario_venta: fila['precio']
        })
    FIN PARA
    INSERTAR_EN_LOTES(detalle_venta, lista_detalles, tamano_lote=10000)

    MOSTRAR "ETL completado con éxito."

FIN ALGORITMO
```
