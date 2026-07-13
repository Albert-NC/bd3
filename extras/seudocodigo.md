@startuml
skinparam roundcorner 10
skinparam ActivityBackgroundColor #FEFEFE
skinparam ActivityBorderColor #333333

start

partition "1. Inicio" {
  :Verificar archivo de entrada "datostiendas.csv";
  if (¿El archivo "datostiendas.csv" existe?) then (Sí)
    :Leer archivo en dataframe:
    df = pd.read_csv("datostiendas.csv");
  else (No)
    :Mostrar error de archivo no encontrado y finalizar;
    end
  endif
}

partition "2. Campos Null y Fechas" {
  if (¿Existen valores nulos en columnas críticas del CSV?) then (Sí)
    :df.dropna(subset=['Transaction_ID', 'Customer_ID', 'products', 'Payment_Method', 'Product_Category', 'Amount', 'Total_Amount', 'Total_Purchases'])
    Eliminar filas incompletas;
  else (No)
  endif

  :Normalizar y adaptar fechas y horas al formato español;

  if (¿Existen registros con misma Transaction_ID, fecha y hora repetidos?) then (Sí)
    :Eliminar registros duplicados de fecha y hora:
    df.drop_duplicates(subset=['Transaction_ID', 'parsed_date', 'parsed_time']);
  else (No)
  endif
}

partition "3. Procesos" {
  if (¿Hay Transaction_ID repetidos en diferentes fechas/horas?) then (Sí)
    :Generar id_venta único agregando un sufijo:
    id_venta = f"{Transaction_ID}-{count}";
  else (No)
    :Asignar id_venta directo:
    id_venta = f"{Transaction_ID}";
  endif
  
  :Inicializar base de datos y limpiar tablas con TRUNCATE;
  :Cargar tablas de catálogos e inicializar mapas;
  :Insertar clientes y productos deduplicados;
  :Cargar ventas, pagos, metodo_pago y detalles por lotes:
  FOR i de 0 a total con paso 10000 DO
     Insertar lote de registros en BD
  END FOR;
}

partition "4. Resultados" {
  :Imprimir conteo total de filas ingresadas por tabla;
  :Mostrar tiempo transcurrido total del proceso ETL;
}

stop
@enduml
