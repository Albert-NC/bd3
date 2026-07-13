import os
import sys
import datetime
import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk
from PIL import Image
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import numpy as np
from sklearn.linear_model import LinearRegression


# 1. Configurar y conectar a Base de Datos MySQL
load_dotenv()

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_USER = os.getenv("DB_USER", "cz")
DB_PASSWORD = os.getenv("DB_PASSWORD", "123456")
DB_NAME = os.getenv("DB_NAME", "tiendaPanDulce")

DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

try:
    engine = create_engine(DATABASE_URL, echo=False)
    # Comprobar la conexión y hacer el nombre del cliente nullable
    with engine.begin() as conn:
        conn.execute(text("SELECT 1"))
        conn.execute(text("ALTER TABLE cliente MODIFY COLUMN nombre VARCHAR(50) NULL;"))
        conn.execute(text("ALTER TABLE metodo_pago MODIFY COLUMN id_transferencia VARCHAR(100) NULL;"))
    SessionLocal = sessionmaker(bind=engine)
except Exception as e:
    # Si falla la base de datos, mostramos error emergente
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(
        "Error de Base de Datos", 
        f"No se pudo conectar a MySQL en {DB_HOST}:{DB_PORT}.\nVerifica que MySQL esté corriendo y tu archivo .env configurado.\nDetalles: {e}"
    )
    sys.exit(1)

# Configurar aspecto visual de CustomTkinter
ctk.set_appearance_mode("light")  # Opciones: system, light, dark
ctk.set_default_color_theme("blue")  # Temas: blue, green, dark-blue

# Paleta de colores verdes y saludables para tiendaPanDulce (estilo nutricional)
COLOR_TERRACOTA = "#2b7a43"          # Verde nutricional primario
COLOR_PRIMARY_LIGHT = "#eaf6ed"      # Verde muy claro/pastel
COLOR_CREMA = "#f4f7f4"              # Fondo claro de la aplicación
COLOR_BARRA_LATERAL = "#132a13"      # Verde oscuro para la barra lateral
COLOR_DURAZNO = "#8fbc8f"            # Verde sage/acento para selección
COLOR_GRIS = "#556b2f"               # Verde oliva/grisáceo para texto
COLOR_TEXTO_SIDEBAR = "#e2ebe2"      # Texto de la barra lateral verde claro


class TiendaApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("tiendaPanDulce - Panel de Administración & POS")
        self.geometry("1150x680")
        self.minsize(1050, 600)
        self.configure(fg_color=COLOR_CREMA)
        
        # Estado interno del carrito de compras
        self.carrito = []  # Items format: {"id_producto": str, "nombre": str, "precio": float, "cantidad": float, "stock_max": float}
        self.productos_db = []
        self.clientes_db = []
        self.tipos_pago_db = []
        self.catalog_widgets = {}
        
        # Cargar datos iniciales
        self.cargar_datos_db()
        
        # --- DISEÑO DE INTERFAZ (PanedWindow Ajustable) ---
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        self.paned_window = tk.PanedWindow(self, orient=tk.HORIZONTAL, sashwidth=6, sashpad=0, bg=COLOR_BARRA_LATERAL, bd=0)
        self.paned_window.pack(fill="both", expand=True)

        # 1. Crear Barra Lateral (Sidebar)
        self.sidebar_frame = ctk.CTkFrame(self.paned_window, width=240, fg_color=COLOR_BARRA_LATERAL, corner_radius=0)
        self.paned_window.add(self.sidebar_frame, minsize=200)
        self.crear_sidebar()
        
        # 2. Contenedor Principal (Main Frame)
        self.main_frame = ctk.CTkFrame(self.paned_window, fg_color=COLOR_CREMA)
        self.paned_window.add(self.main_frame, minsize=700)
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_rowconfigure(1, weight=1)
        
        # 3. Encabezado de Sección con botón de Refrescar
        self.header_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, sticky="ew", pady=(25, 20), padx=20)
        self.header_frame.grid_columnconfigure(0, weight=1)
        
        self.title_box = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        self.title_box.grid(row=0, column=0, sticky="w")
        
        self.label_titulo = ctk.CTkLabel(
            self.title_box, text="Resumen de Negocio", 
            font=ctk.CTkFont(family="Outfit", size=26, weight="bold"),
            text_color="#3a2212"
        )
        self.label_titulo.pack(anchor="w")
        
        self.label_subtitulo = ctk.CTkLabel(
            self.title_box, text="Vista general de ingresos, ventas e inventario en tiempo real.",
            font=ctk.CTkFont(family="Plus Jakarta Sans", size=13),
            text_color=COLOR_GRIS
        )
        self.label_subtitulo.pack(anchor="w")
        
        self.btn_cargar_csv = ctk.CTkButton(
            self.header_frame, text="Cargar CSV", width=140, height=36,
            fg_color="#1f7a3e", hover_color="#124a24", font=ctk.CTkFont(size=12, weight="bold"),
            command=self.manual_importar_csv
        )
        self.btn_cargar_csv.grid(row=0, column=1, sticky="e", padx=(20, 0))
        
        self.btn_refrescar = ctk.CTkButton(
            self.header_frame, text="Refrescar Datos", width=140, height=36,
            fg_color=COLOR_TERRACOTA, hover_color="#1e532f", font=ctk.CTkFont(size=12, weight="bold"),
            command=self.manual_refresh
        )
        self.btn_refrescar.grid(row=0, column=2, sticky="e", padx=(10, 0))
        
        # 4. Crear las vistas/pestañas
        self.crear_vistas()
        
        # Mostrar Dashboard por defecto
        self.mostrar_vista("dashboard")
        
        # Pre-carga del catálogo de la caja en segundo plano (para evitar retrasos en el primer cambio de pestaña)
        self.after(100, lambda: self.actualizar_pos_catalog(rebuild=True))
        
    def cargar_datos_db(self):
        """Carga en memoria los catálogos y productos desde la base de datos MySQL."""
        db = SessionLocal()
        try:
            # Productos
            res_prod = db.execute(text("""
                SELECT p.id_producto, p.sku, p.nombre, p.descripcion, p.precio_unitario, p.stock, c.nombre as categoria, um.abreviatura as unidad_medida 
                FROM producto p
                JOIN categoria c ON p.id_categoria = c.id_categoria
                JOIN unidad_medida um ON p.id_unidad_medida = um.id_unidad_medida
                ORDER BY p.nombre
            """)).mappings().all()
            self.productos_db = [dict(r) for r in res_prod]
            
            # Clientes
            res_cli = db.execute(text("SELECT id_cliente, nombre, apellido, telefono FROM cliente ORDER BY id_cliente DESC")).mappings().all()
            self.clientes_db = [dict(r) for r in res_cli]
            
            # Métodos de Pago
            res_tp = db.execute(text("SELECT id_tipo_pago, nombre FROM tipo_pago ORDER BY nombre")).mappings().all()
            self.tipos_pago_db = [dict(r) for r in res_tp]
        except Exception as e:
            print(f"Error al cargar datos desde base de datos: {e}")
        finally:
            db.close()
            
    # --- CONSTRUCCIÓN DE COMPONENTES DE INTERFAZ ---
    
    def crear_sidebar(self):
        self.sidebar_frame.grid_rowconfigure(7, weight=1)
        
        # Logotipo y marca
        try:
            logo_img = ctk.CTkImage(
                light_image=Image.open("assets/logo.png"),
                dark_image=Image.open("assets/logo.png"),
                size=(50, 50)
            )
            self.logo_label = ctk.CTkLabel(self.sidebar_frame, image=logo_img, text="")
            self.logo_label.grid(row=0, column=0, padx=20, pady=(30, 10))
        except Exception:
            pass # Si el logo falla, no se muestra
            
        self.brand_label = ctk.CTkLabel(
            self.sidebar_frame, text="tiendaPanDulce", 
            font=ctk.CTkFont(family="Outfit", size=18, weight="bold"),
            text_color="#ffffff"
        )
        self.brand_label.grid(row=1, column=0, padx=20, pady=(0, 30))
        
        # Botones de navegación
        self.btn_dashboard = ctk.CTkButton(
            self.sidebar_frame, text=" Dashboard", font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent", text_color=COLOR_TEXTO_SIDEBAR, anchor="w",
            hover_color="#1c3e1c", height=45,
            command=lambda: self.mostrar_vista("dashboard")
        )
        self.btn_dashboard.grid(row=2, column=0, padx=15, pady=5, sticky="ew")
        
        self.btn_caja = ctk.CTkButton(
            self.sidebar_frame, text=" Ventas & Caja", font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent", text_color=COLOR_TEXTO_SIDEBAR, anchor="w",
            hover_color="#1c3e1c", height=45,
            command=lambda: self.mostrar_vista("caja")
        )
        self.btn_caja.grid(row=3, column=0, padx=15, pady=5, sticky="ew")
        
        self.btn_inventario = ctk.CTkButton(
            self.sidebar_frame, text=" Inventario", font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent", text_color=COLOR_TEXTO_SIDEBAR, anchor="w",
            hover_color="#1c3e1c", height=45,
            command=lambda: self.mostrar_vista("inventario")
        )
        self.btn_inventario.grid(row=4, column=0, padx=15, pady=5, sticky="ew")
        
        self.btn_consultas = ctk.CTkButton(
            self.sidebar_frame, text=" Consultas Avanzadas", font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent", text_color=COLOR_TEXTO_SIDEBAR, anchor="w",
            hover_color="#1c3e1c", height=45,
            command=lambda: self.mostrar_vista("consultas")
        )
        self.btn_consultas.grid(row=5, column=0, padx=15, pady=5, sticky="ew")
        
        self.btn_reportes = ctk.CTkButton(
            self.sidebar_frame, text=" Relaciones & Top", font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent", text_color=COLOR_TEXTO_SIDEBAR, anchor="w",
            hover_color="#1c3e1c", height=45,
            command=lambda: self.mostrar_vista("reportes")
        )
        self.btn_reportes.grid(row=6, column=0, padx=15, pady=5, sticky="ew")
        
        # Selector de Tema
        self.theme_label = ctk.CTkLabel(
            self.sidebar_frame, text="Tema Visual:", font=ctk.CTkFont(size=11), text_color=COLOR_GRIS
        )
        self.theme_label.grid(row=8, column=0, padx=20, pady=(20, 5), sticky="w")
        
        self.theme_option = ctk.CTkOptionMenu(
            self.sidebar_frame, values=["Claro", "Oscuro"], 
            fg_color=COLOR_BARRA_LATERAL, button_color=COLOR_BARRA_LATERAL, button_hover_color=COLOR_TERRACOTA,
            dropdown_fg_color=COLOR_BARRA_LATERAL, dropdown_hover_color=COLOR_TERRACOTA,
            command=self.cambiar_tema
        )
        self.theme_option.grid(row=9, column=0, padx=15, pady=(0, 30), sticky="ew")
        
    def crear_vistas(self):
        """Inicializa las 5 pestañas/vistas principales."""
        # --- VISTA 1: DASHBOARD ---
        self.frame_dashboard = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.crear_vista_dashboard()
        
        # --- VISTA 2: CAJA / POS ---
        self.frame_caja = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.crear_vista_caja()
        
        # --- VISTA 3: INVENTARIO ---
        self.frame_inventario = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.crear_vista_inventario()
        
        # --- VISTA 4: REPORTES ---
        self.frame_reportes = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.crear_vista_reportes()
        
        # --- VISTA 5: CONSULTAS ---
        self.frame_consultas = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.crear_vista_consultas()
        
    def mostrar_vista(self, vista_id):
        self.vista_activa = vista_id
        
        # Ocultar todos los frames
        self.frame_dashboard.grid_forget()
        self.frame_caja.grid_forget()
        self.frame_inventario.grid_forget()
        self.frame_reportes.grid_forget()
        self.frame_consultas.grid_forget()
        
        # Desactivar estilos de botones
        self.btn_dashboard.configure(fg_color="transparent", text_color=COLOR_TEXTO_SIDEBAR)
        self.btn_caja.configure(fg_color="transparent", text_color=COLOR_TEXTO_SIDEBAR)
        self.btn_inventario.configure(fg_color="transparent", text_color=COLOR_TEXTO_SIDEBAR)
        self.btn_consultas.configure(fg_color="transparent", text_color=COLOR_TEXTO_SIDEBAR)
        self.btn_reportes.configure(fg_color="transparent", text_color=COLOR_TEXTO_SIDEBAR)
        
        # Mostrar el frame correspondiente y activar botón
        if vista_id == "dashboard":
            self.frame_dashboard.grid(row=1, column=0, sticky="nsew", padx=20, pady=20)
            self.btn_dashboard.configure(fg_color=COLOR_TERRACOTA, text_color="#ffffff")
            self.label_titulo.configure(text="Resumen de Negocio")
            self.label_subtitulo.configure(text="Vista general de ingresos, ventas e inventario en tiempo real.")
            self.actualizar_dashboard()
        elif vista_id == "caja":
            self.frame_caja.grid(row=1, column=0, sticky="nsew", padx=20, pady=20)
            self.btn_caja.configure(fg_color=COLOR_TERRACOTA, text_color="#ffffff")
            self.label_titulo.configure(text="Terminal de Caja & Cobros")
            self.label_subtitulo.configure(text="Registra ventas de manera ágil y reduce stock al instante.")
            self.actualizar_pos_catalog()
            self.actualizar_combos_pos()
        elif vista_id == "inventario":
            self.frame_inventario.grid(row=1, column=0, sticky="nsew", padx=20, pady=20)
            self.btn_inventario.configure(fg_color=COLOR_TERRACOTA, text_color="#ffffff")
            self.label_titulo.configure(text="Gestión de Inventario")
            self.label_subtitulo.configure(text="Visualiza existencias y edita precios y stock de productos.")
            self.actualizar_tabla_inventario()
        elif vista_id == "consultas":
            self.frame_consultas.grid(row=1, column=0, sticky="nsew", padx=20, pady=20)
            self.btn_consultas.configure(fg_color=COLOR_TERRACOTA, text_color="#ffffff")
            self.label_titulo.configure(text="Criterios de Análisis del Proyecto")
            self.label_subtitulo.configure(text="Consultas SQL alineadas a los 5 criterios definidos para Pan Dulce.")
            self.seleccionar_criterio(self.criterio_seleccionado)
        elif vista_id == "reportes":
            self.frame_reportes.grid(row=1, column=0, sticky="nsew", padx=20, pady=20)
            self.btn_reportes.configure(fg_color=COLOR_TERRACOTA, text_color="#ffffff")
            self.label_titulo.configure(text="Análisis de Ventas & Co-ocurrencias")
            self.label_subtitulo.configure(text="Descubre tendencias de venta y asociaciones frecuentes.")
            self.actualizar_reportes()
            
    def cambiar_tema(self, tema):
        if tema == "Claro":
            ctk.set_appearance_mode("light")
        else:
            ctk.set_appearance_mode("dark")
            
    # =====================================================================
    # VISTA 1: DASHBOARD (MÉTRICAS Y ALERTAS)
    # =====================================================================
    def crear_vista_dashboard(self):
        self.frame_dashboard.grid_columnconfigure((0, 1, 2), weight=1)
        self.frame_dashboard.grid_rowconfigure(1, weight=1)
        
        # Tarjetas de métricas
        self.card_ingresos = ctk.CTkFrame(self.frame_dashboard, border_width=1, border_color="#e8ded2", fg_color="#ffffff")
        self.card_ingresos.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        self.lbl_ing_title = ctk.CTkLabel(self.card_ingresos, text="Ingresos Totales", font=ctk.CTkFont(size=12), text_color=COLOR_GRIS)
        self.lbl_ing_title.pack(anchor="w", padx=20, pady=(15, 5))
        self.lbl_ing_val = ctk.CTkLabel(self.card_ingresos, text="$0.00", font=ctk.CTkFont(size=28, weight="bold"), text_color=COLOR_TERRACOTA)
        self.lbl_ing_val.pack(anchor="w", padx=20, pady=(0, 15))
        
        self.card_ventas = ctk.CTkFrame(self.frame_dashboard, border_width=1, border_color="#e8ded2", fg_color="#ffffff")
        self.card_ventas.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")
        self.lbl_vts_title = ctk.CTkLabel(self.card_ventas, text="Ventas Completadas", font=ctk.CTkFont(size=12), text_color=COLOR_GRIS)
        self.lbl_vts_title.pack(anchor="w", padx=20, pady=(15, 5))
        self.lbl_vts_val = ctk.CTkLabel(self.card_ventas, text="0", font=ctk.CTkFont(size=28, weight="bold"), text_color=COLOR_BARRA_LATERAL)
        self.lbl_vts_val.pack(anchor="w", padx=20, pady=(0, 15))
        
        self.card_alertas = ctk.CTkFrame(self.frame_dashboard, border_width=1, border_color="#e8ded2", fg_color="#ffffff")
        self.card_alertas.grid(row=0, column=2, padx=10, pady=10, sticky="nsew")
        self.lbl_alt_title = ctk.CTkLabel(self.card_alertas, text="Productos Stock Crítico", font=ctk.CTkFont(size=12), text_color=COLOR_GRIS)
        self.lbl_alt_title.pack(anchor="w", padx=20, pady=(15, 5))
        self.lbl_alt_val = ctk.CTkLabel(self.card_alertas, text="0", font=ctk.CTkFont(size=28, weight="bold"), text_color="#9b2c2c")
        self.lbl_alt_val.pack(anchor="w", padx=20, pady=(0, 15))
        
        # Alertas de stock bajo en panel inferior
        self.panel_detalles = ctk.CTkFrame(self.frame_dashboard, border_width=1, border_color="#e8ded2", fg_color="#ffffff")
        self.panel_detalles.grid(row=1, column=0, columnspan=3, padx=10, pady=15, sticky="nsew")
        self.panel_detalles.grid_columnconfigure(0, weight=1)
        self.panel_detalles.grid_rowconfigure(1, weight=1)
        
        self.lbl_det_title = ctk.CTkLabel(
            self.panel_detalles, text="Alertas Críticas de Inventario (Existencias <= 20)", 
            font=ctk.CTkFont(size=15, weight="bold"), text_color="#3a2212"
        )
        self.lbl_det_title.grid(row=0, column=0, padx=20, pady=15, sticky="w")
        
        # Scrollable list para bajo stock
        self.scroll_alertas = ctk.CTkScrollableFrame(self.panel_detalles, fg_color="transparent")
        self.scroll_alertas.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="nsew")
        
    def actualizar_dashboard(self):
        """Ejecuta consultas de resumen para el panel de bienvenida."""
        db = SessionLocal()
        try:
            # Consultar ingresos
            total_ingresos = db.execute(text("SELECT SUM(monto_pago) FROM pago")).scalar() or 0.0
            # Cantidad ventas
            total_ventas = db.execute(text("SELECT COUNT(*) FROM venta")).scalar() or 0
            # Alertas stock
            stock_bajo_count = sum(1 for p in self.productos_db if p["stock"] <= 20)
            
            # Actualizar labels
            self.lbl_ing_val.configure(text=f"${total_ingresos:,.2f}")
            self.lbl_vts_val.configure(text=str(total_ventas))
            self.lbl_alt_val.configure(text=str(stock_bajo_count))
            
            # Limpiar y pintar alertas de stock
            for widget in self.scroll_alertas.winfo_children():
                widget.destroy()
                
            bajos = [p for p in self.productos_db if p["stock"] <= 20]
            if not bajos:
                lbl = ctk.CTkLabel(
                    self.scroll_alertas, text="✓ Todo el inventario se encuentra en niveles de stock óptimos.", 
                    font=ctk.CTkFont(size=13, slant="italic"), text_color=COLOR_GRIS
                )
                lbl.pack(pady=20)
            else:
                for idx, p in enumerate(bajos):
                    lbl_item = ctk.CTkFrame(self.scroll_alertas, fg_color="#fed7d7", corner_radius=8, height=45)
                    lbl_item.pack(fill="x", pady=5)
                    lbl_item.pack_propagate(False)
                    
                    lbl_txt = ctk.CTkLabel(
                        lbl_item, text=f"⚠ ALERTA: El producto '{p['nombre']}' ({p['sku']}) tiene stock de {p['stock']} unidades.",
                        font=ctk.CTkFont(size=12, weight="bold"), text_color="#9b2c2c"
                    )
                    lbl_txt.pack(side="left", padx=15)
        except Exception as e:
            print(f"Error actualizando dashboard: {e}")
        finally:
            db.close()
            
    # =====================================================================
    # VISTA 2: CAJA / PUNTO DE VENTA (POS)
    # =====================================================================
    def crear_vista_caja(self):
        self.frame_caja.grid_columnconfigure(0, weight=6) # Catálogo
        self.frame_caja.grid_columnconfigure(1, weight=4) # Carrito
        self.frame_caja.grid_rowconfigure(0, weight=1)
        
        # 2.1 Panel de Catálogo (Izquierda)
        self.panel_catalogo = ctk.CTkFrame(self.frame_caja, fg_color="transparent")
        self.panel_catalogo.grid(row=0, column=0, padx=(0, 10), sticky="nsew")
        self.panel_catalogo.grid_columnconfigure(0, weight=1)
        self.panel_catalogo.grid_rowconfigure(1, weight=1)
        
        # Buscador
        self.search_pos = ctk.CTkEntry(
            self.panel_catalogo, placeholder_text="Buscar pan o productos...", 
            font=ctk.CTkFont(size=13), height=40
        )
        self.search_pos.grid(row=0, column=0, pady=(0, 10), sticky="ew")
        self.search_pos.bind("<KeyRelease>", lambda e: self.actualizar_pos_catalog())
        
        # Cuadrícula/Lista scrollable de productos
        self.scroll_pos_prod = ctk.CTkScrollableFrame(self.panel_catalogo, fg_color="#ffffff", border_width=1, border_color="#e8ded2")
        self.scroll_pos_prod.grid(row=1, column=0, sticky="nsew")
        
        # 2.2 Panel de Carrito (Derecha)
        self.panel_carrito = ctk.CTkFrame(self.frame_caja, border_width=1, border_color="#e8ded2", fg_color="#ffffff")
        self.panel_carrito.grid(row=0, column=1, padx=(10, 0), sticky="nsew")
        self.panel_carrito.grid_columnconfigure(0, weight=1)
        self.panel_carrito.grid_rowconfigure(3, weight=1) # El listado es el que expande
        
        # Encabezado Carrito
        self.lbl_cart_header = ctk.CTkLabel(
            self.panel_carrito, text="Detalle de Venta", font=ctk.CTkFont(size=16, weight="bold"), text_color="#3a2212"
        )
        self.lbl_cart_header.grid(row=0, column=0, padx=20, pady=(15, 5), sticky="w")
        
        # Selector Cliente
        self.cli_frame = ctk.CTkFrame(self.panel_carrito, fg_color="transparent")
        self.cli_frame.grid(row=1, column=0, padx=20, pady=5, sticky="ew")
        self.lbl_cli = ctk.CTkLabel(self.cli_frame, text="Cliente:", font=ctk.CTkFont(size=12, weight="bold"))
        self.lbl_cli.pack(side="left", padx=(0, 5))
        self.combo_clientes = ctk.CTkOptionMenu(
            self.cli_frame, fg_color="#ffffff", text_color=COLOR_BARRA_LATERAL,
            button_color=COLOR_TERRACOTA, button_hover_color=COLOR_BARRA_LATERAL
        )
        self.combo_clientes.pack(side="left", fill="x", expand=True)
        self.btn_registrar_cliente = ctk.CTkButton(
            self.cli_frame, text="+", width=30, height=28,
            fg_color=COLOR_TERRACOTA, hover_color="#1e532f", font=ctk.CTkFont(size=14, weight="bold"),
            command=self.abrir_modal_registrar_cliente
        )
        self.btn_registrar_cliente.pack(side="right", padx=(5, 0))
        self.btn_buscar_cliente = ctk.CTkButton(
            self.cli_frame, text="🔍", width=30, height=28,
            fg_color=COLOR_TERRACOTA, hover_color="#1e532f", font=ctk.CTkFont(size=12, weight="bold"),
            command=self.abrir_modal_buscar_cliente
        )
        self.btn_buscar_cliente.pack(side="right", padx=(5, 0))
        
        # Selector Tipo Pago
        self.pay_frame = ctk.CTkFrame(self.panel_carrito, fg_color="transparent")
        self.pay_frame.grid(row=2, column=0, padx=20, pady=5, sticky="ew")
        self.lbl_pay = ctk.CTkLabel(self.pay_frame, text="Pago:", font=ctk.CTkFont(size=12, weight="bold"))
        self.lbl_pay.pack(side="left")
        self.combo_pago = ctk.CTkOptionMenu(
            self.pay_frame, fg_color="#ffffff", text_color=COLOR_BARRA_LATERAL,
            button_color=COLOR_TERRACOTA, button_hover_color=COLOR_BARRA_LATERAL
        )
        self.combo_pago.pack(side="left", fill="x", expand=True, padx=(22, 0))
        
        # Lista de Items agregados
        self.scroll_cart = ctk.CTkScrollableFrame(self.panel_carrito, fg_color="transparent")
        self.scroll_cart.grid(row=3, column=0, padx=20, pady=10, sticky="nsew")
        
        # Resumen y Total
        self.summary_frame = ctk.CTkFrame(self.panel_carrito, fg_color=COLOR_CREMA, corner_radius=8, height=130)
        self.summary_frame.grid(row=4, column=0, padx=20, pady=15, sticky="ew")
        self.summary_frame.pack_propagate(False)
        
        self.lbl_total_txt = ctk.CTkLabel(self.summary_frame, text="Total a Cobrar:", font=ctk.CTkFont(size=14, weight="bold"), text_color=COLOR_GRIS)
        self.lbl_total_txt.pack(anchor="w", padx=20, pady=(15, 0))
        self.lbl_total_val = ctk.CTkLabel(self.summary_frame, text="$0.00", font=ctk.CTkFont(size=32, weight="bold"), text_color=COLOR_TERRACOTA)
        self.lbl_total_val.pack(anchor="w", padx=20, pady=(0, 10))
        
        # Botón Cobrar
        self.btn_cobrar = ctk.CTkButton(
            self.panel_carrito, text="Cobrar y Registrar Venta", font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=COLOR_TERRACOTA, hover_color="#1e532f", height=45,
            command=self.procesar_cobro
        )
        self.btn_cobrar.grid(row=5, column=0, padx=20, pady=(0, 20), sticky="ew")
        
    def actualizar_combos_pos(self, select_client_id=None):
        # Clientes
        cli_names = []
        # Para evitar saturar Tkinter con los 86,674 clientes (lo cual impide abrir la ventana desplegable),
        # solo cargamos los primeros 10 clientes del historial. El buscador general (🔍) permite buscar al resto.
        # Filtrar solo clientes con nombres válidos para evitar mostrar IDs vacíos
        clientes_validos = [c for c in self.clientes_db if c.get('nombre') and c.get('nombre').strip()]
        for c in clientes_validos[:10]:
            nom_mostrar = c['nombre']
            ape_mostrar = f" {c['apellido']}" if c['apellido'] is not None else ""
            cli_names.append(f"{nom_mostrar}{ape_mostrar} (ID: {c['id_cliente']})")
            
        # Si se especificó un cliente a seleccionar, asegurar que esté en la lista de opciones
        if select_client_id:
            target_cli = next((c for c in self.clientes_db if c['id_cliente'] == select_client_id), None)
            if target_cli:
                nom_c = target_cli['nombre'] if target_cli['nombre'] is not None else "Cliente"
                ape_c = f" {target_cli['apellido']}" if target_cli['apellido'] is not None else ""
                val_to_add = f"{nom_c}{ape_c} (ID: {target_cli['id_cliente']})"
                if val_to_add not in cli_names:
                    cli_names.append(val_to_add)
            
        if cli_names:
            self.combo_clientes.configure(values=cli_names)
            if select_client_id:
                # Seleccionar el string correspondiente al ID
                val_to_set = next((v for v in cli_names if f"(ID: {select_client_id})" in v), cli_names[0])
                self.combo_clientes.set(val_to_set)
            else:
                self.combo_clientes.set(cli_names[0])
            
        # Métodos de Pago
        pay_names = [f"{tp['nombre']} (ID: {tp['id_tipo_pago']})" for tp in self.tipos_pago_db]
        if pay_names:
            self.combo_pago.configure(values=pay_names)
            self.combo_pago.set(pay_names[0])
            
    def actualizar_pos_catalog(self, rebuild=False):
        busqueda = self.search_pos.get().lower()
        
        # Si no hay widgets creados o se pide reconstrucción total
        if not self.catalog_widgets or rebuild:
            # Limpiar el contenedor de productos
            for widget in self.scroll_pos_prod.winfo_children():
                widget.destroy()
            self.catalog_widgets = {}
            
            # Cargar los productos filtrados según la búsqueda inicial
            for p in self.productos_db:
                item_frame = ctk.CTkFrame(self.scroll_pos_prod, border_width=1, border_color="#e8ded2", fg_color="#ffffff", height=70)
                
                # Texto descriptivo
                lbl_title = ctk.CTkLabel(item_frame, text=p["nombre"], font=ctk.CTkFont(size=13, weight="bold"), text_color=COLOR_BARRA_LATERAL)
                lbl_title.place(x=15, y=10)
                
                lbl_sub = ctk.CTkLabel(
                    item_frame, text=f"Categoría: {p['categoria']}  |  Stock: {p['stock']} u.", 
                    font=ctk.CTkFont(size=11), text_color=COLOR_GRIS
                )
                lbl_sub.place(x=15, y=32)
                
                lbl_price = ctk.CTkLabel(item_frame, text=f"${p['precio_unitario']:.2f}", font=ctk.CTkFont(size=15, weight="bold"), text_color=COLOR_TERRACOTA)
                lbl_price.place(x=320, y=22)
                
                # Botón Agregar
                btn_add = ctk.CTkButton(
                    item_frame, text="+ Añadir", width=80, height=28, 
                    fg_color=COLOR_TERRACOTA, hover_color="#1e532f",
                    command=lambda pid=p["id_producto"]: self.agregar_al_carrito(pid)
                )
                btn_add.place(x=410, y=20)
                
                self.catalog_widgets[p["id_producto"]] = {
                    "frame": item_frame,
                    "lbl_sub": lbl_sub,
                    "lbl_price": lbl_price
                }
        else:
            # Si los widgets ya existen, simplemente actualizamos las etiquetas de stock y precio en milisegundos
            for p in self.productos_db:
                widgets = self.catalog_widgets.get(p["id_producto"])
                if widgets:
                    widgets["lbl_sub"].configure(text=f"Categoría: {p['categoria']}  |  Stock: {p['stock']} u.")
                    widgets["lbl_price"].configure(text=f"${p['precio_unitario']:.2f}")

        # Mostrar u ocultar widgets según la búsqueda de forma instantánea
        for pid, widgets in self.catalog_widgets.items():
            p = next((prod for prod in self.productos_db if prod["id_producto"] == pid), None)
            if p:
                if busqueda in p["nombre"].lower() or busqueda in p["categoria"].lower():
                    widgets["frame"].pack(fill="x", pady=4)
                else:
                    widgets["frame"].pack_forget()
            
    def agregar_al_carrito(self, id_producto):
        prod = next((p for p in self.productos_db if p["id_producto"] == id_producto), None)
        if not prod:
            return
            
        if prod["stock"] <= 0:
            messagebox.showwarning("Sin Stock", f"El producto '{prod['nombre']}' se encuentra agotado en inventario.")
            return
            
        # Comprobar si ya existe
        exist = next((i for i in self.carrito if i["id_producto"] == id_producto), None)
        if exist:
            if exist["cantidad"] >= prod["stock"]:
                messagebox.showwarning("Límite Alcanzado", f"Solo hay {prod['stock']} unidades disponibles de '{prod['nombre']}'.")
                return
            exist["cantidad"] += 1
        else:
            self.carrito.append({
                "id_producto": id_producto,
                "nombre": prod["nombre"],
                "precio": prod["precio_unitario"],
                "cantidad": 1,
                "stock_max": prod["stock"]
            })
            
        self.actualizar_vista_carrito()
        
    def cambiar_cantidad_carrito(self, id_producto, delta):
        item = next((i for i in self.carrito if i["id_producto"] == id_producto), None)
        if not item:
            return
            
        item["cantidad"] += delta
        if item["cantidad"] <= 0:
            self.carrito = [i for i in self.carrito if i["id_producto"] != id_producto]
        elif item["cantidad"] > item["stock_max"]:
            messagebox.showwarning("Límite Alcanzado", f"El stock máximo disponible de '{item['nombre']}' es {item['stock_max']} u.")
            item["cantidad"] = item["stock_max"]
            
        self.actualizar_vista_carrito()
        
    def actualizar_vista_carrito(self):
        # Limpiar
        for widget in self.scroll_cart.winfo_children():
            widget.destroy()
            
        if not self.carrito:
            lbl = ctk.CTkLabel(
                self.scroll_cart, text="El carrito está vacío.\nHaz clic en + Añadir en el catálogo.", 
                font=ctk.CTkFont(size=12, slant="italic"), text_color=COLOR_GRIS
            )
            lbl.pack(pady=40)
            self.lbl_total_val.configure(text="$0.00")
            return
            
        total = 0.0
        for item in self.carrito:
            item_total = item["precio"] * item["cantidad"]
            total += item_total
            
            cart_row = ctk.CTkFrame(self.scroll_cart, fg_color="transparent")
            cart_row.pack(fill="x", pady=5)
            
            lbl_name = ctk.CTkLabel(cart_row, text=item["nombre"], font=ctk.CTkFont(size=12, weight="bold"), anchor="w")
            lbl_name.pack(side="left", fill="x", expand=True)
            
            btn_minus = ctk.CTkButton(
                cart_row, text="-", width=22, height=22, fg_color="#e8ded2", text_color=COLOR_BARRA_LATERAL,
                hover_color=COLOR_DURAZNO,
                command=lambda pid=item["id_producto"]: self.cambiar_cantidad_carrito(pid, -1)
            )
            btn_minus.pack(side="left", padx=5)
            
            lbl_qty = ctk.CTkLabel(cart_row, text=str(item["cantidad"]), font=ctk.CTkFont(size=12, weight="bold"), width=20)
            lbl_qty.pack(side="left")
            
            btn_plus = ctk.CTkButton(
                cart_row, text="+", width=22, height=22, fg_color="#e8ded2", text_color=COLOR_BARRA_LATERAL,
                hover_color=COLOR_DURAZNO,
                command=lambda pid=item["id_producto"]: self.cambiar_cantidad_carrito(pid, 1)
            )
            btn_plus.pack(side="left", padx=5)
            
            lbl_row_total = ctk.CTkLabel(cart_row, text=f"${item_total:.2f}", font=ctk.CTkFont(size=12, weight="bold"), width=65, anchor="e")
            lbl_row_total.pack(side="left", padx=(10, 0))
            
        self.lbl_total_val.configure(text=f"${total:,.2f}")
        
    def registrar_venta_db(self, id_cliente, id_tipo_pago, monto_total, id_venta, id_pago, id_transferencia):
        db = SessionLocal()
        try:
            # 1. Comprobar stock una vez más
            for item in self.carrito:
                p_check = db.execute(
                    text("SELECT stock, nombre FROM producto WHERE id_producto = :id"),
                    {"id": item["id_producto"]}
                ).fetchone()
                
                if not p_check or p_check[0] < item["cantidad"]:
                    messagebox.showerror(
                        "Stock Insuficiente", 
                        f"El stock actual de '{p_check[1]}' cambió y no alcanza. Disponible: {p_check[0]}"
                    )
                    return False

            fecha_act = datetime.date.today()
            hora_act = datetime.datetime.now().time()
            
            # 2. Guardar Venta, Pago y MetodoPago
            db.execute(
                text("INSERT INTO venta (id_venta, fecha, hora, id_cliente) VALUES (:id, :f, :h, :c)"),
                {"id": id_venta, "f": fecha_act, "h": hora_act, "c": id_cliente}
            )
            db.execute(
                text("INSERT INTO pago (id_pago, monto_pago) VALUES (:id, :m)"),
                {"id": id_pago, "m": monto_total}
            )
            db.execute(
                text("""
                    INSERT INTO metodo_pago (id_venta, id_pago, id_transferencia, id_tipo_pago) 
                    VALUES (:v, :p, :t, :tp)
                """),
                {"v": id_venta, "p": id_pago, "t": id_transferencia, "tp": id_tipo_pago}
            )
            
            # 3. Guardar Detalles y Reducir Stock
            for item in self.carrito:
                db.execute(
                    text("""
                        INSERT INTO detalle_venta (id_venta, id_producto, cantidad, precio_unitario_venta) 
                        VALUES (:v, :p, :c, :pu)
                    """),
                    {"v": id_venta, "p": item["id_producto"], "c": item["cantidad"], "pu": item["precio"]}
                )
                db.execute(
                    text("UPDATE producto SET stock = stock - :qty WHERE id_producto = :id"),
                    {"qty": item["cantidad"], "id": item["id_producto"]}
                )
                
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            messagebox.showerror("Error en Transacción", f"No se pudo procesar la venta. Detalles: {e}")
            return False
        finally:
            db.close()

    def procesar_cobro(self):
        if not self.carrito:
            messagebox.showwarning("Carrito Vacío", "No hay productos en el carrito para cobrar.")
            return
            
        # Extraer IDs de los Combos
        cliente_sel = self.combo_clientes.get()
        # Formato: "Nombre Apellido (ID: X)"
        id_cliente = cliente_sel.split("(ID: ")[1].replace(")", "")
        
        pago_sel = self.combo_pago.get()
        # Formato: "Metodo (ID: TP-X)"
        id_tipo_pago = pago_sel.split("(ID: ")[1].replace(")", "")
        
        monto_total = sum(i["precio"] * i["cantidad"] for i in self.carrito)
        
        # Comprobar si el método de pago es Efectivo
        if "efectivo" in pago_sel.lower():
            self.abrir_cobro_efectivo(cliente_sel, id_cliente, pago_sel, id_tipo_pago, monto_total)
        elif "tarjeta" in pago_sel.lower():
            # Pago con Tarjeta directo (sin solicitar código)
            ts = datetime.datetime.now().strftime("%y%m%d%H%M%S")
            id_venta = f"V-{ts}"
            id_pago = f"PAG-{ts}"
            id_transferencia = f"TX-{ts}"
            
            # Copiar carrito antes de limpiar
            carrito_copia = list(self.carrito)
            
            if self.registrar_venta_db(id_cliente, id_tipo_pago, monto_total, id_venta, id_pago, id_transferencia):
                # Limpiar carrito
                self.carrito = []
                self.actualizar_vista_carrito()
                self.cargar_datos_db()
                self.actualizar_pos_catalog()
                
                # Mostrar voucher
                self.abrir_voucher_window(id_venta, pago_sel, monto_total, id_transferencia)
        else:
            # Pago móvil (PLIN, Yape) - Solicitar código de transferencia/verificación
            self.abrir_cobro_transferencia(cliente_sel, id_cliente, pago_sel, id_tipo_pago, monto_total)

    def abrir_cobro_efectivo(self, cliente_sel, id_cliente, pago_sel, id_tipo_pago, monto_total):
        modal = ctk.CTkToplevel(self)
        modal.title("Pago en Efectivo")
        modal.geometry("380x320")
        modal.resizable(False, False)
        modal.configure(fg_color=COLOR_CREMA)
        modal.grab_set()
        
        lbl_title = ctk.CTkLabel(
            modal, text="Cobro en Efectivo", 
            font=ctk.CTkFont(family="Outfit", size=18, weight="bold"),
            text_color=COLOR_BARRA_LATERAL
        )
        lbl_title.pack(pady=15)
        
        lbl_total = ctk.CTkLabel(
            modal, text=f"Total a Cobrar: ${monto_total:,.2f}", 
            font=ctk.CTkFont(family="Outfit", size=16, weight="bold"),
            text_color=COLOR_TERRACOTA
        )
        lbl_total.pack(pady=10)
        
        lbl_prompt = ctk.CTkLabel(
            modal, text="Monto recibido del cliente ($):", 
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=COLOR_GRIS
        )
        lbl_prompt.pack(pady=(10, 5))
        
        entry_pago = ctk.CTkEntry(
            modal, placeholder_text="Ej: 100.00", width=180, height=36,
            font=ctk.CTkFont(size=14)
        )
        entry_pago.pack(pady=5)
        entry_pago.focus()
        
        lbl_error = ctk.CTkLabel(
            modal, text="", 
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#9b2c2c"
        )
        lbl_error.pack(pady=5)
        
        def realizar_pago():
            monto_recibido_str = entry_pago.get().strip()
            try:
                monto_recibido = float(monto_recibido_str)
                if monto_recibido < 0:
                    raise ValueError
            except ValueError:
                lbl_error.configure(text="Monto inválido. Ingrese un número positivo.")
                return
                
            if monto_recibido < monto_total:
                lbl_error.configure(text=f"Monto insuficiente. Falta: ${(monto_total - monto_recibido):,.2f}")
                return
                
            # Generar identificadores
            ts = datetime.datetime.now().strftime("%y%m%d%H%M%S")
            id_venta = f"V-{ts}"
            id_pago = f"PAG-{ts}"
            vuelto = monto_recibido - monto_total
            # Guardamos el detalle de efectivo en el campo id_transferencia para el reporte
            id_transferencia = f"CASH:recibido={monto_recibido},vuelto={vuelto}"
            
            # Copiar carrito antes de limpiar
            carrito_copia = list(self.carrito)
            
            if self.registrar_venta_db(id_cliente, id_tipo_pago, monto_total, id_venta, id_pago, id_transferencia):
                # Limpiar carrito
                self.carrito = []
                self.actualizar_vista_carrito()
                self.cargar_datos_db()
                self.actualizar_pos_catalog()
                
                # Cerrar modal de cobro
                modal.destroy()
                
                # Calcular vuelto y abrir boleta
                vuelto = monto_recibido - monto_total
                self.abrir_boleta_window(id_venta, cliente_sel, carrito_copia, monto_total, monto_recibido, vuelto)
                
        btn_pagar = ctk.CTkButton(
            modal, text="Cobrar y Emitir Boleta", fg_color=COLOR_TERRACOTA, hover_color="#1e532f",
            font=ctk.CTkFont(size=13, weight="bold"), height=36,
            command=realizar_pago
        )
        btn_pagar.pack(pady=15)
        
        # Vincular la tecla Enter para procesar el pago directamente
        entry_pago.bind("<Return>", lambda e: realizar_pago())

    def abrir_boleta_window(self, id_venta, cliente_sel, carrito, total, recibido, vuelto):
        boleta = ctk.CTkToplevel(self)
        boleta.title("Boleta de Venta")
        boleta.geometry("420x580")
        boleta.resizable(False, False)
        boleta.configure(fg_color="#ffffff")
        boleta.grab_set()
        
        fecha_str = datetime.date.today().strftime("%Y-%m-%d")
        hora_str = datetime.datetime.now().strftime("%H:%M:%S")
        
        content = []
        content.append("=========================================")
        content.append("            TIENDA PAN DULCE             ")
        content.append("         Panel de Administración         ")
        content.append("=========================================")
        content.append(f"Boleta ID: {id_venta}")
        content.append(f"Fecha: {fecha_str}     Hora: {hora_str}")
        content.append(f"Cliente: {cliente_sel}")
        content.append(f"Método de Pago: Efectivo")
        content.append("-----------------------------------------")
        content.append(f"{'Cant':<5}{'Producto':<25}{'Total':>10}")
        content.append("-----------------------------------------")
        
        for item in carrito:
            cant_str = f"{int(item['cantidad'])} u"
            prod_name = item['nombre']
            if len(prod_name) > 23:
                prod_name = prod_name[:21] + ".."
            item_total_str = f"${(item['precio'] * item['cantidad']):,.2f}"
            content.append(f"{cant_str:<5}{prod_name:<25}{item_total_str:>10}")
            
        content.append("-----------------------------------------")
        content.append(f"{'TOTAL A PAGAR:':<30}${total:,.2f}")
        content.append(f"{'Efectivo Recibido:':<30}${recibido:,.2f}")
        content.append(f"{'Vuelto (Cambio):':<30}${vuelto:,.2f}")
        content.append("=========================================")
        content.append("         ¡Gracias por su compra!         ")
        content.append("=========================================")
        
        text_str = "\n".join(content)
        
        textbox = ctk.CTkTextbox(
            boleta, font=ctk.CTkFont(family="Courier", size=12),
            fg_color="#ffffff", text_color="#1a1a1a", border_width=1, border_color="#cccccc"
        )
        textbox.pack(fill="both", expand=True, padx=20, pady=(20, 10))
        textbox.insert("1.0", text_str)
        textbox.configure(state="disabled")
        
        btn_cerrar = ctk.CTkButton(
            boleta, text="Cerrar", fg_color=COLOR_BARRA_LATERAL, hover_color="#1c3e1c",
            font=ctk.CTkFont(size=13, weight="bold"), height=36,
            command=boleta.destroy
        )
        btn_cerrar.pack(pady=(0, 20))

    def abrir_voucher_window(self, id_venta, pago_sel, total, id_transferencia):
        voucher = ctk.CTkToplevel(self)
        voucher.title("Voucher de Pago")
        voucher.geometry("420x480")
        voucher.resizable(False, False)
        voucher.configure(fg_color="#ffffff")
        voucher.grab_set()
        
        fecha_str = datetime.date.today().strftime("%Y-%m-%d")
        hora_str = datetime.datetime.now().strftime("%H:%M:%S")
        
        import random
        cod_aut = f"{random.randint(100000, 999999)}"
        
        content = []
        content.append("=========================================")
        content.append("                 VOUCHER                 ")
        content.append("           TRANSACCIÓN SIMULADA          ")
        content.append("=========================================")
        content.append("Establecimiento: TIENDA PAN DULCE")
        content.append(f"Venta ID: {id_venta}")
        content.append(f"Fecha: {fecha_str}     Hora: {hora_str}")
        content.append(f"Medio de Pago: {pago_sel}")
        content.append("Estado: TRANSACCIÓN APROBADA")
        content.append("-----------------------------------------")
        content.append(f"{'IMPORTE COBRADO:':<30}${total:,.2f}")
        content.append("-----------------------------------------")
        content.append(f"Operación: {id_transferencia}")
        content.append(f"Cód. Autorización: {cod_aut}")
        content.append("=========================================")
        content.append("           TRANSACCIÓN SIMULADA          ")
        content.append("            SIN VALOR COMERCIAL          ")
        content.append("=========================================")
        
        text_str = "\n".join(content)
        
        textbox = ctk.CTkTextbox(
            voucher, font=ctk.CTkFont(family="Courier", size=12),
            fg_color="#ffffff", text_color="#1a1a1a", border_width=1, border_color="#cccccc"
        )
        textbox.pack(fill="both", expand=True, padx=20, pady=(20, 10))
        textbox.insert("1.0", text_str)
        textbox.configure(state="disabled")
        
        btn_cerrar = ctk.CTkButton(
            voucher, text="Cerrar", fg_color=COLOR_BARRA_LATERAL, hover_color="#1c3e1c",
            font=ctk.CTkFont(size=13, weight="bold"), height=36,
            command=voucher.destroy
        )
        btn_cerrar.pack(pady=(0, 20))

    # =====================================================================
    # VISTA 3: INVENTARIO (TABLA Y EDICIÓN)
    # =====================================================================
    def crear_vista_inventario(self):
        self.frame_inventario.grid_columnconfigure(0, weight=1)
        self.frame_inventario.grid_rowconfigure(1, weight=1)
        
        # Contenedor superior para buscador y botón de nuevo producto
        self.inv_header_frame = ctk.CTkFrame(self.frame_inventario, fg_color="transparent")
        self.inv_header_frame.grid(row=0, column=0, pady=(0, 15), sticky="ew")
        
        self.search_inv = ctk.CTkEntry(
            self.inv_header_frame, placeholder_text="Filtrar inventario por nombre o SKU...", 
            font=ctk.CTkFont(size=13), height=40
        )
        self.search_inv.pack(side="left", fill="x", expand=True)
        self.search_inv.bind("<KeyRelease>", lambda e: self.filtrar_tabla_inventario())
        
        # Estructura de Tabla usando ttk.Treeview estilizado
        self.style = ttk.Style()
        self.style.theme_use("default")
        self.style.configure(
            "Custom.Treeview", background="#ffffff", foreground="#3a2212", 
            rowheight=30, fieldbackground="#ffffff", font=("Plus Jakarta Sans", 11)
        )
        # Limpiar mapas predeterminados para que funcionen las etiquetas (tags background) en Tk 8.6
        self.style.map("Custom.Treeview", background=[], foreground=[])
        self.style.map("Custom.Treeview", background=[("selected", COLOR_DURAZNO)])
        self.style.configure("Custom.Treeview.Heading", font=("Outfit", 12, "bold"), background=COLOR_PRIMARY_LIGHT, foreground=COLOR_BARRA_LATERAL)
        
        self.tabla_frame = ttk.Frame(self.frame_inventario)
        self.tabla_frame.grid(row=1, column=0, sticky="nsew")
        
        self.tabla = ttk.Treeview(
            self.tabla_frame, columns=("sku", "nombre", "categoria", "unidad_medida", "precio", "stock"), 
            show="headings", style="Custom.Treeview"
        )
        # Configurar colores de tags para existencias bajas (<3 en rojo, normales en azul/celeste)
        self.tabla.tag_configure("critico", background="#ffcccc", foreground="#9b2c2c")
        self.tabla.tag_configure("normal", background="#e6f2ff", foreground="#004080")
        
        self.tabla.heading("sku", text="SKU")
        self.tabla.heading("nombre", text="Nombre del Producto")
        self.tabla.heading("categoria", text="Categoría")
        self.tabla.heading("unidad_medida", text="U.M.")
        self.tabla.heading("precio", text="Precio Unitario")
        self.tabla.heading("stock", text="Stock Existente")
        
        self.tabla.column("sku", width=100, anchor="center")
        self.tabla.column("nombre", width=280, anchor="w")
        self.tabla.column("categoria", width=150, anchor="center")
        self.tabla.column("unidad_medida", width=90, anchor="center")
        self.tabla.column("precio", width=110, anchor="e")
        self.tabla.column("stock", width=110, anchor="center")
        
        self.scrollbar = ttk.Scrollbar(self.tabla_frame, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=self.scrollbar.set)
        
        self.tabla.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        
        self.tabla.bind("<<TreeviewSelect>>", self.al_seleccionar_tabla)
        
        # Formulario de edición rápida
        self.edit_form = ctk.CTkFrame(self.frame_inventario, border_width=1, border_color="#e8ded2", fg_color="#ffffff", height=100)
        self.edit_form.grid(row=2, column=0, pady=(20, 0), sticky="ew")
        
        self.lbl_edit_name = ctk.CTkLabel(self.edit_form, text="Producto no seleccionado", font=ctk.CTkFont(size=13, weight="bold"), text_color=COLOR_BARRA_LATERAL)
        self.lbl_edit_name.place(x=20, y=35)
        
        self.entry_precio = ctk.CTkEntry(self.edit_form, placeholder_text="Precio ($)", width=120)
        self.entry_precio.place(x=380, y=32)
        
        self.entry_stock = ctk.CTkEntry(self.edit_form, placeholder_text="Stock", width=120)
        self.entry_stock.place(x=520, y=32)
        
        self.btn_guardar = ctk.CTkButton(
            self.edit_form, text="Guardar Cambios", fg_color=COLOR_TERRACOTA, hover_color="#1e532f",
            command=self.guardar_edicion_producto
        )
        self.btn_guardar.place(x=660, y=32)
        
        self.btn_eliminar = ctk.CTkButton(
            self.edit_form, text="Eliminar", fg_color="#9b2c2c", hover_color="#7b1c1c",
            width=100, command=self.eliminar_producto
        )
        self.btn_eliminar.place(x=810, y=32)
        
        self.selected_prod_id = None
        
    def actualizar_tabla_inventario(self):
        # Limpiar
        self.tabla.delete(*self.tabla.get_children())
        
        for p in self.productos_db:
            # Menos de 3 unidades en rojo, >= 3 en azul celeste
            tag = "critico" if p["stock"] < 3 else "normal"
            um = p.get("unidad_medida", "Und")
            self.tabla.insert(
                "", "end", iid=p["id_producto"], 
                values=(p["sku"], p["nombre"], p["categoria"], um, f"${p['precio_unitario']:.2f}", f"{p['stock']} u."),
                tags=(tag,)
            )
            
    def filtrar_tabla_inventario(self):
        term = self.search_inv.get().lower()
        self.tabla.delete(*self.tabla.get_children())
        
        for p in self.productos_db:
            if term in p["nombre"].lower() or term in p["sku"].lower() or term in p["categoria"].lower():
                # Menos de 3 unidades en rojo, >= 3 en azul celeste
                tag = "critico" if p["stock"] < 3 else "normal"
                um = p.get("unidad_medida", "Und")
                self.tabla.insert(
                    "", "end", iid=p["id_producto"], 
                    values=(p["sku"], p["nombre"], p["categoria"], um, f"${p['precio_unitario']:.2f}", f"{p['stock']} u."),
                    tags=(tag,)
                )
                
    def al_seleccionar_tabla(self, event):
        sel = self.tabla.selection()
        if not sel:
            return
        self.selected_prod_id = sel[0]
        p = next((prod for prod in self.productos_db if prod["id_producto"] == self.selected_prod_id), None)
        if p:
            self.lbl_edit_name.configure(text=f"Editando: {p['nombre']}")
            self.entry_precio.delete(0, "end")
            self.entry_precio.insert(0, str(p["precio_unitario"]))
            self.entry_stock.delete(0, "end")
            self.entry_stock.insert(0, str(p["stock"]))
            
    def guardar_edicion_producto(self):
        if not self.selected_prod_id:
            messagebox.showwarning("Selección Requerida", "Por favor selecciona un producto de la tabla antes de guardar.")
            return
            
        try:
            precio = float(self.entry_precio.get())
            stock = float(self.entry_stock.get())
            if precio < 0 or stock < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Valores Inválidos", "Por favor ingresa números válidos y positivos para precio y stock.")
            return
            
        db = SessionLocal()
        try:
            db.execute(
                text("UPDATE producto SET precio_unitario = :p, stock = :s WHERE id_producto = :id"),
                {"p": precio, "s": stock, "id": self.selected_prod_id}
            )
            db.commit()
            messagebox.showinfo("Guardado", "Cambios del producto aplicados exitosamente.")
            
            # Limpiar e ir a refrescar
            self.lbl_edit_name.configure(text="Producto no seleccionado")
            self.entry_precio.delete(0, "end")
            self.entry_stock.delete(0, "end")
            self.selected_prod_id = None
            
            self.cargar_datos_db()
            self.actualizar_tabla_inventario()
            self.actualizar_pos_catalog()
        except Exception as e:
            db.rollback()
            messagebox.showerror("Error al guardar", f"No se pudieron guardar los cambios en MySQL. Detalles: {e}")
        finally:
            db.close()

    # =====================================================================
    # VISTA 4: REPORTES AVANZADOS (TOP VENTAS Y CO-OCURRENCIA)
    # =====================================================================
    def crear_vista_reportes(self):
        self.frame_reportes.grid_columnconfigure(0, weight=1)
        self.frame_reportes.grid_columnconfigure(1, weight=1)
        self.frame_reportes.grid_rowconfigure(0, weight=1)
        
        # 4.1 Panel Izquierdo: Top Vendidos
        self.panel_top = ctk.CTkFrame(self.frame_reportes, border_width=1, border_color="#e8ded2", fg_color="#ffffff")
        self.panel_top.grid(row=0, column=0, padx=(0, 10), sticky="nsew")
        self.panel_top.grid_columnconfigure(0, weight=1)
        self.panel_top.grid_rowconfigure(2, weight=1)
        
        self.lbl_top_title = ctk.CTkLabel(
            self.panel_top, text="Productos Más Vendidos", font=ctk.CTkFont(size=15, weight="bold"), text_color="#3a2212"
        )
        self.lbl_top_title.grid(row=0, column=0, padx=20, pady=15, sticky="w")
        
        # Conmutador Semana / Mes
        self.periodo_var = ctk.StringVar(value="semana")
        self.seg_control = ctk.CTkSegmentedButton(
            self.panel_top, values=["Esta Semana", "Este Mes"], 
            selected_color=COLOR_TERRACOTA,
            command=self.cambiar_periodo_top
        )
        self.seg_control.grid(row=1, column=0, padx=20, pady=(0, 15), sticky="w")
        self.seg_control.set("Esta Semana")
        
        # Tabla de top
        self.top_table_frame = ttk.Frame(self.panel_top)
        self.top_table_frame.grid(row=2, column=0, padx=20, pady=(0, 20), sticky="nsew")
        
        self.tabla_top = ttk.Treeview(
            self.top_table_frame, columns=("nombre", "cant", "ingresos"), 
            show="headings", style="Custom.Treeview"
        )
        self.tabla_top.heading("nombre", text="Producto")
        self.tabla_top.heading("cant", text="Cantidad Vendida")
        self.tabla_top.heading("ingresos", text="Ingresos Generados")
        self.tabla_top.column("nombre", width=180, anchor="w")
        self.tabla_top.column("cant", width=100, anchor="center")
        self.tabla_top.column("ingresos", width=120, anchor="e")
        
        self.tabla_top.pack(fill="both", expand=True)
        
        # 4.2 Panel Derecho: Asociación (Co-ocurrencia)
        self.panel_asoc = ctk.CTkFrame(self.frame_reportes, border_width=1, border_color="#e8ded2", fg_color="#ffffff")
        self.panel_asoc.grid(row=0, column=1, padx=(10, 0), sticky="nsew")
        self.panel_asoc.grid_columnconfigure(0, weight=1)
        self.panel_asoc.grid_rowconfigure(2, weight=1)
        
        self.lbl_asoc_title = ctk.CTkLabel(
            self.panel_asoc, text="Recomendaciones por Co-ocurrencia", 
            font=ctk.CTkFont(size=15, weight="bold"), text_color="#3a2212"
        )
        self.lbl_asoc_title.grid(row=0, column=0, padx=20, pady=15, sticky="w")
        
        self.lbl_asoc_desc = ctk.CTkLabel(
            self.panel_asoc, text="Parejas de productos que frecuentemente se adquieren juntos.",
            font=ctk.CTkFont(size=11, slant="italic"), text_color=COLOR_GRIS
        )
        self.lbl_asoc_desc.grid(row=1, column=0, padx=20, pady=(0, 10), sticky="w")
        
        self.scroll_asoc = ctk.CTkScrollableFrame(self.panel_asoc, fg_color="transparent")
        self.scroll_asoc.grid(row=2, column=0, padx=20, pady=(0, 20), sticky="nsew")
        
    def cambiar_periodo_top(self, val):
        periodo = "semana" if val == "Esta Semana" else "mes"
        self.periodo_var.set(periodo)
        self.actualizar_top_vendidos()
        
    def actualizar_reportes(self):
        self.actualizar_top_vendidos()
        self.actualizar_asociaciones()
        
    def actualizar_top_vendidos(self):
        periodo = self.periodo_var.get()
        dias = 7 if periodo == "semana" else 30
        
        # Limpiar
        self.tabla_top.delete(*self.tabla_top.get_children())
        
        db = SessionLocal()
        try:
            query = text(f"""
                SELECT p.nombre, SUM(d.cantidad) AS total_vendido, (SUM(d.cantidad) * p.precio_unitario) AS ingresos
                FROM detalle_venta d
                JOIN producto p ON d.id_producto = p.id_producto
                JOIN venta v ON d.id_venta = v.id_venta
                WHERE v.fecha >= DATE_SUB(CURDATE(), INTERVAL {dias} DAY)
                GROUP BY p.id_producto
                ORDER BY total_vendido DESC
                LIMIT 10
            """)
            result = db.execute(query).fetchall()
            for r in result:
                self.tabla_top.insert(
                    "", "end", values=(r[0], f"{r[1]} u.", f"${r[2]:,.2f}")
                )
        except Exception as e:
            print(f"Error consultando top productos: {e}")
        finally:
            db.close()
            
    def actualizar_asociaciones(self):
        # Limpiar
        for widget in self.scroll_asoc.winfo_children():
            widget.destroy()
            
        db = SessionLocal()
        try:
            query = text("""
                SELECT 
                    p1.nombre AS producto_A, 
                    p2.nombre AS producto_B, 
                    COUNT(*) AS veces_juntos
                FROM detalle_venta d1
                JOIN detalle_venta d2 ON d1.id_venta = d2.id_venta AND d1.id_producto < d2.id_producto
                JOIN producto p1 ON d1.id_producto = p1.id_producto
                JOIN producto p2 ON d2.id_producto = p2.id_producto
                GROUP BY d1.id_producto, d2.id_producto
                ORDER BY veces_juntos DESC
                LIMIT 10
            """)
            result = db.execute(query).fetchall()
            
            if not result:
                lbl = ctk.CTkLabel(
                    self.scroll_asoc, text="No hay suficientes datos de co-ocurrencia en la BD.", 
                    font=ctk.CTkFont(size=12, slant="italic"), text_color=COLOR_GRIS
                )
                lbl.pack(pady=40)
                return
                
            for r in result:
                card = ctk.CTkFrame(self.scroll_asoc, border_width=1, border_color="#e8ded2", fg_color=COLOR_CREMA, height=60)
                card.pack(fill="x", pady=4)
                card.pack_propagate(False)
                
                # Texto de productos
                lbl_names = ctk.CTkLabel(
                    card, text=f"{r[0]}  +  {r[1]}", 
                    font=ctk.CTkFont(size=12, weight="bold"), text_color=COLOR_BARRA_LATERAL
                )
                lbl_names.place(x=15, y=18)
                
                # Badge cantidad
                lbl_qty = ctk.CTkLabel(
                    card, text=f"Juntos {r[2]} veces", 
                    font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TERRACOTA,
                    fg_color=COLOR_PRIMARY_LIGHT, corner_radius=10, width=120, height=24
                )
                lbl_qty.place(x=290, y=18)
        except Exception as e:
            print(f"Error consultando asociaciones: {e}")
        finally:
            db.close()

    def crear_vista_consultas(self):
        self.frame_consultas.grid_columnconfigure((0, 1, 2), weight=1)
        self.frame_consultas.grid_rowconfigure(3, weight=1)
        
        # Tarjetas (Fila 0)
        self.tarjetas_criterios = {}
        
        # Tarjeta 1: Registro de Ventas Diarias
        self.crear_tarjeta_criterio(
            self.frame_consultas, 1, "Ventas Diarias", 
            "Consolida ventas, unidades vendidas e ingresos totales por fecha.", 
            0, 0, self.seleccionar_criterio,
            bg_color="#ffffff", border_color="#e8ded2", badge_color=COLOR_TERRACOTA, text_color=COLOR_BARRA_LATERAL, desc_color=COLOR_GRIS
        )
        
        # Tarjeta 2: Alertas de Stock
        self.crear_tarjeta_criterio(
            self.frame_consultas, 2, "Alertas de Stock", 
            "Monitorea niveles de inventario y genera alertas de reposición inmediata.", 
            0, 1, self.seleccionar_criterio,
            bg_color="#ffffff", border_color="#e8ded2", badge_color=COLOR_TERRACOTA, text_color=COLOR_BARRA_LATERAL, desc_color=COLOR_GRIS
        )
        
        # Tarjeta 3: Control de Vencimientos
        self.crear_tarjeta_criterio(
            self.frame_consultas, 3, "Control de Vencimientos", 
            "Identifica productos perecibles que están vencidos o próximos a expirar.", 
            0, 2, self.seleccionar_criterio,
            bg_color="#ffffff", border_color="#e8ded2", badge_color=COLOR_TERRACOTA, text_color=COLOR_BARRA_LATERAL, desc_color=COLOR_GRIS
        )
        
        # Tarjeta 4: Resumen de Métodos de Pago
        self.crear_tarjeta_criterio(
            self.frame_consultas, 4, "Resumen de Métodos de Pago", 
            "Concilia montos y porcentajes de transacciones por Efectivo, Yape y PLIN.", 
            1, 0, self.seleccionar_criterio,
            bg_color="#ffffff", border_color="#e8ded2", badge_color=COLOR_TERRACOTA, text_color=COLOR_BARRA_LATERAL, desc_color=COLOR_GRIS
        )
        
        # Tarjeta 5: Horarios de Mayor Actividad
        self.crear_tarjeta_criterio(
            self.frame_consultas, 5, "Horarios de Mayor Actividad", 
            "Analiza el volumen de ventas e ingresos por cada hora del día.", 
            1, 1, self.seleccionar_criterio,
            bg_color="#ffffff", border_color="#e8ded2", badge_color=COLOR_TERRACOTA, text_color=COLOR_BARRA_LATERAL, desc_color=COLOR_GRIS
        )
        
        # Tarjeta 6: Pronóstico de Ventas
        self.crear_tarjeta_criterio(
            self.frame_consultas, 6, "Pronóstico de Ventas", 
            "Proyecta ingresos diarios para los próximos 7 días mediante regresión lineal.", 
            1, 2, self.seleccionar_criterio,
            bg_color="#ffffff", border_color="#e8ded2", badge_color=COLOR_TERRACOTA, text_color=COLOR_BARRA_LATERAL, desc_color=COLOR_GRIS
        )
        
        # Panel de Detalle
        self.panel_consulta_detalle = ctk.CTkFrame(
            self.frame_consultas, fg_color=COLOR_PRIMARY_LIGHT, border_width=1, border_color="#d0e2d5",
            corner_radius=8
        )
        self.panel_consulta_detalle.grid(row=2, column=0, columnspan=3, padx=5, pady=(15, 10), sticky="ew")
        
        self.lbl_consulta_titulo = ctk.CTkLabel(
            self.panel_consulta_detalle, text="",
            font=ctk.CTkFont(family="Outfit", size=15, weight="bold"),
            text_color=COLOR_BARRA_LATERAL
        )
        self.lbl_consulta_titulo.pack(anchor="w", padx=20, pady=(12, 2))
        
        self.lbl_consulta_desc = ctk.CTkLabel(
            self.panel_consulta_detalle, text="",
            font=ctk.CTkFont(size=11),
            text_color=COLOR_GRIS
        )
        self.lbl_consulta_desc.pack(anchor="w", padx=20, pady=(0, 12))
        
        # Tabla de resultados
        self.table_consultas_frame = ttk.Frame(self.frame_consultas)
        self.table_consultas_frame.grid(row=3, column=0, columnspan=3, padx=5, pady=(5, 0), sticky="nsew")
        
        self.tabla_consultas = ttk.Treeview(
            self.table_consultas_frame, show="headings", style="Custom.Treeview"
        )
        self.scrollbar_consultas = ttk.Scrollbar(self.table_consultas_frame, orient="vertical", command=self.tabla_consultas.yview)
        self.tabla_consultas.configure(yscrollcommand=self.scrollbar_consultas.set)
        
        self.tabla_consultas.pack(side="left", fill="both", expand=True)
        self.scrollbar_consultas.pack(side="right", fill="y")
        
        # Vincular doble clic para ver reporte diario por cliente (solo en criterio 1)
        self.tabla_consultas.bind("<Double-1>", self.on_tabla_consultas_double_click)
        
        self.criterio_seleccionado = 1

    def crear_tarjeta_criterio(self, parent, num, titulo, desc, row, col, cmd, 
                               bg_color="#ffffff", border_color="#e8ded2", 
                               badge_color=COLOR_TERRACOTA, text_color=COLOR_BARRA_LATERAL,
                               desc_color=COLOR_GRIS, height=125, columnspan=1):
        card = ctk.CTkFrame(
            parent, fg_color=bg_color, border_width=1, border_color=border_color,
            height=height, corner_radius=8
        )
        card.grid(row=row, column=col, columnspan=columnspan, padx=5, pady=5, sticky="nsew")
        card.grid_propagate(False)
        
        # Badge de número
        badge = ctk.CTkLabel(
            card, text=str(num), font=ctk.CTkFont(size=11, weight="bold"),
            fg_color=badge_color, text_color="#ffffff",
            width=20, height=20, corner_radius=10
        )
        badge.place(x=15, y=12)
        
        # Título
        lbl_titulo = ctk.CTkLabel(
            card, text=titulo, font=ctk.CTkFont(family="Outfit", size=13, weight="bold"),
            text_color=text_color, anchor="w"
        )
        lbl_titulo.place(x=45, y=10)
        
        # Descripción
        lbl_desc = ctk.CTkLabel(
            card, text=desc, font=ctk.CTkFont(size=10),
            text_color=desc_color, justify="left", anchor="w",
            wraplength=280 if columnspan > 1 else 145
        )
        lbl_desc.place(x=15, y=40)
        
        def al_hacer_clic(event):
            cmd(num)
            
        card.bind("<Button-1>", al_hacer_clic)
        badge.bind("<Button-1>", al_hacer_clic)
        lbl_titulo.bind("<Button-1>", al_hacer_clic)
        lbl_desc.bind("<Button-1>", al_hacer_clic)
        
        self.tarjetas_criterios[num] = card

    def seleccionar_criterio(self, num):
        self.criterio_seleccionado = num
        
        for c_num, card in self.tarjetas_criterios.items():
            if c_num == num:
                card.configure(border_color=COLOR_TERRACOTA, border_width=2)
            else:
                card.configure(border_color="#e8ded2", border_width=1)
                
        self.actualizar_vista_consultas()

    def actualizar_vista_consultas(self):
        self.tabla_consultas.delete(*self.tabla_consultas.get_children())
        
        db = SessionLocal()
        try:
            if self.criterio_seleccionado == 1:
                self.lbl_consulta_titulo.configure(text="Registro de Ventas Diarias")
                self.lbl_consulta_desc.configure(text="Consolida ventas, unidades vendidas e ingresos totales por fecha.")
                
                self.tabla_consultas.configure(columns=("fecha", "ventas", "unidades", "total"))
                self.tabla_consultas.heading("fecha", text="Fecha")
                self.tabla_consultas.heading("ventas", text="Num Ventas")
                self.tabla_consultas.heading("unidades", text="Unidades Vendidas")
                self.tabla_consultas.heading("total", text="Total Facturado")
                
                self.tabla_consultas.column("fecha", width=150, anchor="center")
                self.tabla_consultas.column("ventas", width=120, anchor="center")
                self.tabla_consultas.column("unidades", width=150, anchor="center")
                self.tabla_consultas.column("total", width=180, anchor="e")
                
                query = text("""
                    SELECT 
                        v.fecha AS Fecha,
                        COUNT(DISTINCT v.id_venta) AS `Num Ventas`,
                        COALESCE(dv_sum.total_qty, 0) AS `Unidades Vendidas`,
                        SUM(p.monto_pago) AS `Total Facturado`
                    FROM venta v
                    JOIN metodo_pago mp ON v.id_venta = mp.id_venta
                    JOIN pago p ON mp.id_pago = p.id_pago
                    LEFT JOIN (
                        SELECT v2.fecha, SUM(dv.cantidad) AS total_qty
                        FROM detalle_venta dv
                        JOIN venta v2 ON dv.id_venta = v2.id_venta
                        GROUP BY v2.fecha
                    ) dv_sum ON v.fecha = dv_sum.fecha
                    GROUP BY v.fecha
                    ORDER BY v.fecha DESC
                """)
                result = db.execute(query).fetchall()
                for r in result:
                    self.tabla_consultas.insert(
                        "", "end", values=(str(r[0]), f"{r[1]:,}", f"{int(r[2]):,}.00", f"${r[3]:,.2f}")
                    )
                    
            elif self.criterio_seleccionado == 2:
                self.lbl_consulta_titulo.configure(text="Alertas de Stock")
                self.lbl_consulta_desc.configure(text="Monitorea niveles de inventario y genera alertas de reposición inmediata.")
                
                self.tabla_consultas.configure(columns=("producto", "categoria", "unidad_medida", "stock", "vendidos", "estado"))
                self.tabla_consultas.heading("producto", text="Producto")
                self.tabla_consultas.heading("categoria", text="Categoría")
                self.tabla_consultas.heading("unidad_medida", text="U.M.")
                self.tabla_consultas.heading("stock", text="Stock Actual")
                self.tabla_consultas.heading("vendidos", text="Unidades Vendidas")
                self.tabla_consultas.heading("estado", text="Estado Stock")
                
                self.tabla_consultas.column("producto", width=220, anchor="w")
                self.tabla_consultas.column("categoria", width=130, anchor="center")
                self.tabla_consultas.column("unidad_medida", width=80, anchor="center")
                self.tabla_consultas.column("stock", width=110, anchor="center")
                self.tabla_consultas.column("vendidos", width=130, anchor="center")
                self.tabla_consultas.column("estado", width=110, anchor="center")
                
                query = text("""
                    SELECT 
                        p.nombre AS Producto,
                        c.nombre AS Categoria,
                        um.abreviatura AS `Unidad Medida`,
                        p.stock AS `Stock Actual`,
                        COALESCE(SUM(dv.cantidad), 0) AS `Unidades Vendidas`,
                        CASE WHEN p.stock <= 20 THEN 'REPONER' ELSE 'OK' END AS `Estado Stock`
                    FROM producto p
                    JOIN categoria c ON p.id_categoria = c.id_categoria
                    JOIN unidad_medida um ON p.id_unidad_medida = um.id_unidad_medida
                    LEFT JOIN detalle_venta dv ON p.id_producto = dv.id_producto
                    GROUP BY p.id_producto, um.abreviatura
                    ORDER BY `Estado Stock` DESC, `Stock Actual` ASC
                """)
                result = db.execute(query).fetchall()
                for r in result:
                    self.tabla_consultas.insert(
                        "", "end", values=(r[0], r[1], r[2], f"{r[3]:,.2f}", f"{int(r[4]):,}.00", r[5])
                    )
                    
            elif self.criterio_seleccionado == 3:
                self.lbl_consulta_titulo.configure(text="Control de Vencimientos")
                self.lbl_consulta_desc.configure(text="Identifica productos perecibles que están vencidos o próximos a expirar.")
                
                self.tabla_consultas.configure(columns=("producto", "categoria", "vencimiento", "alerta"))
                self.tabla_consultas.heading("producto", text="Producto")
                self.tabla_consultas.heading("categoria", text="Categoría")
                self.tabla_consultas.heading("vencimiento", text="Fecha Vencimiento")
                self.tabla_consultas.heading("alerta", text="Estado Caducidad")
                
                self.tabla_consultas.column("producto", width=250, anchor="w")
                self.tabla_consultas.column("categoria", width=150, anchor="center")
                self.tabla_consultas.column("vencimiento", width=180, anchor="center")
                self.tabla_consultas.column("alerta", width=150, anchor="center")
                
                query = text("""
                    SELECT 
                        p.nombre AS Producto,
                        c.nombre AS Categoria,
                        p.fecha_caducidad AS `Fecha Vencimiento`,
                        CASE 
                            WHEN p.fecha_caducidad IS NULL THEN 'No aplica'
                            WHEN p.fecha_caducidad <= CURDATE() THEN 'VENCIDO'
                            WHEN p.fecha_caducidad <= DATE_ADD(CURDATE(), INTERVAL 7 DAY) THEN 'POR VENCER'
                            ELSE 'VIGENTE'
                        END AS `Estado Caducidad`
                    FROM producto p
                    JOIN categoria c ON p.id_categoria = c.id_categoria
                    WHERE p.fecha_caducidad IS NOT NULL OR c.nombre IN ('Perecederos', 'Panaderia', 'Lacteos')
                    ORDER BY 
                        CASE WHEN `Estado Caducidad` = 'VENCIDO' THEN 1
                             WHEN `Estado Caducidad` = 'POR VENCER' THEN 2
                             WHEN `Estado Caducidad` = 'VIGENTE' THEN 3
                             ELSE 4 END ASC,
                        p.fecha_caducidad ASC
                """)
                result = db.execute(query).fetchall()
                for r in result:
                    m_vencimiento = str(r[2]) if r[2] is not None else "N/A"
                    self.tabla_consultas.insert(
                        "", "end", values=(r[0], r[1], m_vencimiento, r[3])
                    )
                    
            elif self.criterio_seleccionado == 4:
                self.lbl_consulta_titulo.configure(text="Resumen de Métodos de Pago")
                self.lbl_consulta_desc.configure(text="Conciliación de montos y porcentajes de transacciones por Efectivo, Yape y PLIN.")
                
                self.tabla_consultas.configure(columns=("metodo", "ventas", "monto", "porcentaje"))
                self.tabla_consultas.heading("metodo", text="Metodo Pago")
                self.tabla_consultas.heading("ventas", text="Num Ventas")
                self.tabla_consultas.heading("monto", text="Monto Total")
                self.tabla_consultas.heading("porcentaje", text="Porcentaje Ventas")
                
                self.tabla_consultas.column("metodo", width=180, anchor="center")
                self.tabla_consultas.column("ventas", width=150, anchor="center")
                self.tabla_consultas.column("monto", width=200, anchor="e")
                self.tabla_consultas.column("porcentaje", width=150, anchor="center")
                
                query = text("""
                    SELECT 
                        tp.nombre AS `Metodo Pago`,
                        COUNT(mp.id_venta) AS `Num Ventas`,
                        SUM(p.monto_pago) AS `Monto Total`,
                        ROUND((COUNT(mp.id_venta) * 100.0 / COALESCE((SELECT NULLIF(COUNT(*), 0) FROM metodo_pago), 1)), 2) AS `Porcentaje Ventas`
                    FROM tipo_pago tp
                    LEFT JOIN metodo_pago mp ON tp.id_tipo_pago = mp.id_tipo_pago
                    LEFT JOIN pago p ON mp.id_pago = p.id_pago
                    GROUP BY tp.id_tipo_pago
                    ORDER BY `Monto Total` DESC
                """)
                result = db.execute(query).fetchall()
                for r in result:
                    monto_total = r[2] if r[2] is not None else 0.0
                    porcentaje = r[3] if r[3] is not None else 0.0
                    self.tabla_consultas.insert(
                        "", "end", values=(r[0], f"{r[1]:,}", f"${monto_total:,.2f}", f"{porcentaje:,.2f}%")
                    )
                    
            elif self.criterio_seleccionado == 5:
                self.lbl_consulta_titulo.configure(text="Horarios de Mayor Actividad")
                self.lbl_consulta_desc.configure(text="Analiza el volumen de ventas e ingresos por cada hora del día.")
                
                self.tabla_consultas.configure(columns=("hora", "ventas", "ingresos", "ticket"))
                self.tabla_consultas.heading("hora", text="Hora del Día")
                self.tabla_consultas.heading("ventas", text="Num Ventas")
                self.tabla_consultas.heading("ingresos", text="Ingresos Totales")
                self.tabla_consultas.heading("ticket", text="Ticket Promedio")
                
                self.tabla_consultas.column("hora", width=150, anchor="center")
                self.tabla_consultas.column("ventas", width=150, anchor="center")
                self.tabla_consultas.column("ingresos", width=200, anchor="e")
                self.tabla_consultas.column("ticket", width=200, anchor="e")
                
                query = text("""
                    SELECT 
                        HOUR(v.hora) AS `Hora Del Dia`,
                        COUNT(DISTINCT v.id_venta) AS `Num Ventas`,
                        COALESCE(SUM(p.monto_pago), 0) AS `Ingresos Totales`,
                        ROUND(AVG(p.monto_pago), 2) AS `Ticket Promedio`
                    FROM venta v
                    JOIN metodo_pago mp ON v.id_venta = mp.id_venta
                    JOIN pago p ON mp.id_pago = p.id_pago
                    GROUP BY HOUR(v.hora)
                    ORDER BY `Num Ventas` DESC
                """)
                result = db.execute(query).fetchall()
                for r in result:
                    self.tabla_consultas.insert(
                        "", "end", values=(f"{r[0]:02d}:00", f"{r[1]:,}", f"${r[2]:,.2f}", f"${r[3]:,.2f}")
                    )
                    
            elif self.criterio_seleccionado == 6:
                self.lbl_consulta_titulo.configure(text="Pronóstico de Ventas (Próximos 7 días)")
                self.lbl_consulta_desc.configure(text="Modelo Predictivo de Regresión Lineal entrenado con ingresos históricos diarios.")
                
                self.tabla_consultas.configure(columns=("fecha", "dia", "monto", "tendencia"))
                self.tabla_consultas.heading("fecha", text="Fecha Proyectada")
                self.tabla_consultas.heading("dia", text="Día de la Semana")
                self.tabla_consultas.heading("monto", text="Ingresos Proyectados")
                self.tabla_consultas.heading("tendencia", text="Tendencia General")
                
                self.tabla_consultas.column("fecha", width=180, anchor="center")
                self.tabla_consultas.column("dia", width=150, anchor="center")
                self.tabla_consultas.column("monto", width=200, anchor="e")
                self.tabla_consultas.column("tendencia", width=180, anchor="center")
                
                # 1. Obtener datos históricos de ingresos diarios (ordenados cronológicamente)
                query = text("""
                    SELECT v.fecha, SUM(p.monto_pago) AS total
                    FROM venta v
                    JOIN metodo_pago mp ON v.id_venta = mp.id_venta
                    JOIN pago p ON mp.id_pago = p.id_pago
                    GROUP BY v.fecha
                    ORDER BY v.fecha ASC
                """)
                result = db.execute(query).fetchall()
                
                if result:
                    # 2. Entrenar Modelo de Regresión Lineal de Scikit-Learn (y = mx + b)
                    n = len(result)
                    X = np.array(range(1, n + 1)).reshape(-1, 1)
                    y = np.array([float(r[1]) for r in result])
                    
                    model = LinearRegression()
                    model.fit(X, y)
                    
                    # Extraer pendiente (coef_) para determinar tendencia
                    m = model.coef_[0]
                    
                    # 3. Generar pronósticos para los próximos 7 días
                    last_date = result[-1][0]
                    dias_semana_es = {
                        0: "Lunes", 1: "Martes", 2: "Miércoles", 3: "Jueves",
                        4: "Viernes", 5: "Sábado", 6: "Domingo"
                    }
                    
                    tendencia_txt = "CRECIENTE (Abastecer)" if m > 0 else "DECRECIENTE (Promociones)"
                    
                    for i in range(1, 8):
                        proj_x = n + i
                        proj_y = max(0.0, float(model.predict([[proj_x]])[0]))
                        proj_date = last_date + datetime.timedelta(days=i)
                        dia_sem = dias_semana_es[proj_date.weekday()]
                        
                        self.tabla_consultas.insert(
                            "", "end", values=(proj_date.strftime("%Y-%m-%d"), dia_sem, f"${proj_y:,.2f}", tendencia_txt)
                        )
                else:
                    self.tabla_consultas.insert("", "end", values=("Sin datos", "N/A", "$0.00", "N/A"))
        except Exception as e:
            print(f"Error actualizando vista de consultas: {e}")
        finally:
            db.close()

    def on_tabla_consultas_double_click(self, event):
        # Solo responder si estamos en el criterio 1 (Ventas Diarias)
        if self.criterio_seleccionado != 1:
            return
            
        selection = self.tabla_consultas.selection()
        if not selection:
            return
            
        item = self.tabla_consultas.item(selection[0])
        if not item or 'values' not in item or not item['values']:
            return
            
        fecha_sel = item['values'][0]
        self.abrir_reporte_ventas_diarias_por_fecha(fecha_sel)

    def abrir_cobro_transferencia(self, cliente_sel, id_cliente, pago_sel, id_tipo_pago, monto_total):
        modal = ctk.CTkToplevel(self)
        modal.title(f"Pago por {pago_sel}")
        modal.geometry("380x320")
        modal.resizable(False, False)
        modal.configure(fg_color=COLOR_CREMA)
        modal.after(10, modal.grab_set)
        
        lbl_title = ctk.CTkLabel(
            modal, text=f"Cobro por {pago_sel}", 
            font=ctk.CTkFont(family="Outfit", size=18, weight="bold"),
            text_color=COLOR_BARRA_LATERAL
        )
        lbl_title.pack(pady=15)
        
        lbl_total = ctk.CTkLabel(
            modal, text=f"Total a Cobrar: ${monto_total:,.2f}", 
            font=ctk.CTkFont(family="Outfit", size=16, weight="bold"),
            text_color=COLOR_TERRACOTA
        )
        lbl_total.pack(pady=10)
        
        lbl_prompt = ctk.CTkLabel(
            modal, text="N° Operación / Código Verificación:", 
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=COLOR_GRIS
        )
        lbl_prompt.pack(pady=(10, 5))
        
        entry_codigo = ctk.CTkEntry(
            modal, placeholder_text="Ingrese el código...", width=200, height=36,
            font=ctk.CTkFont(size=14)
        )
        entry_codigo.pack(pady=5)
        entry_codigo.focus()
        
        lbl_error = ctk.CTkLabel(
            modal, text="", 
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#9b2c2c"
        )
        lbl_error.pack(pady=5)
        
        def realizar_pago():
            id_trans = entry_codigo.get().strip()
            if not id_trans:
                lbl_error.configure(text="El código de verificación es obligatorio.")
                return
                
            # Validar que para Yape y PLIN el código sea exactamente 6 números
            pago_lower = pago_sel.lower()
            if "yape" in pago_lower or "plin" in pago_lower:
                if not id_trans.isdigit() or len(id_trans) != 6:
                    lbl_error.configure(text="El código debe ser de exactamente 6 dígitos numéricos.")
                    return
                
            # Generar identificadores
            ts = datetime.datetime.now().strftime("%y%m%d%H%M%S")
            id_venta = f"V-{ts}"
            id_pago = f"PAG-{ts}"
            
            # Copiar carrito antes de limpiar
            carrito_copia = list(self.carrito)
            
            if self.registrar_venta_db(id_cliente, id_tipo_pago, monto_total, id_venta, id_pago, id_trans):
                # Limpiar carrito
                self.carrito = []
                self.actualizar_vista_carrito()
                self.cargar_datos_db()
                self.actualizar_pos_catalog()
                
                # Cerrar modal
                modal.destroy()
                
                # Mostrar voucher
                self.abrir_voucher_window(id_venta, pago_sel, monto_total, id_trans)
                
        btn_pagar = ctk.CTkButton(
            modal, text="Confirmar y Emitir Boleta", fg_color=COLOR_TERRACOTA, hover_color="#1e532f",
            font=ctk.CTkFont(size=13, weight="bold"), height=36,
            command=realizar_pago
        )
        btn_pagar.pack(pady=15)
        
        entry_codigo.bind("<Return>", lambda e: realizar_pago())

    def abrir_reporte_ventas_diarias_por_fecha(self, fecha_sel):
        modal = ctk.CTkToplevel(self)
        modal.title(f"Reporte de Ventas - {fecha_sel}")
        modal.geometry("900x500")
        modal.resizable(False, False)
        modal.configure(fg_color=COLOR_CREMA)
        modal.after(10, modal.grab_set)
        
        # Título
        lbl_title = ctk.CTkLabel(
            modal, text=f"Detalle de Ventas por Cliente — {fecha_sel}",
            font=ctk.CTkFont(family="Outfit", size=16, weight="bold"),
            text_color=COLOR_BARRA_LATERAL
        )
        lbl_title.pack(pady=(15, 10))
        
        # Frame de la tabla
        table_frame = ttk.Frame(modal)
        table_frame.pack(padx=20, pady=5, fill="both", expand=True)
        
        # Crear Treeview
        columns = ("cliente", "productos", "total", "metodo", "pagado_con", "vuelto", "transferencia")
        tabla = ttk.Treeview(table_frame, columns=columns, show="headings", style="Custom.Treeview")
        
        tabla.heading("cliente", text="Cliente")
        tabla.heading("productos", text="Productos Comprados")
        tabla.heading("total", text="Total a Pagar")
        tabla.heading("metodo", text="Método Pago")
        tabla.heading("pagado_con", text="Cancelado Con")
        tabla.heading("vuelto", text="Vuelto")
        tabla.heading("transferencia", text="Código / Operación")
        
        tabla.column("cliente", width=140, anchor="w")
        tabla.column("productos", width=220, anchor="w")
        tabla.column("total", width=90, anchor="e")
        tabla.column("metodo", width=90, anchor="center")
        tabla.column("pagado_con", width=90, anchor="e")
        tabla.column("vuelto", width=90, anchor="e")
        tabla.column("transferencia", width=120, anchor="center")
        
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tabla.yview)
        tabla.configure(yscrollcommand=scrollbar.set)
        
        tabla.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Consultar la Base de Datos
        db = SessionLocal()
        try:
            # Obtener todas las ventas del día
            query_ventas = text("""
                SELECT 
                    v.id_venta,
                    COALESCE(CONCAT(c.nombre, ' ', COALESCE(c.apellido, '')), 'Público General') AS cliente,
                    tp.nombre AS metodo_pago,
                    p.monto_pago AS total_pago,
                    mp.id_transferencia
                FROM venta v
                LEFT JOIN cliente c ON v.id_cliente = c.id_cliente
                JOIN metodo_pago mp ON v.id_venta = mp.id_venta
                JOIN tipo_pago tp ON mp.id_tipo_pago = tp.id_tipo_pago
                JOIN pago p ON mp.id_pago = p.id_pago
                WHERE v.fecha = :fecha
                ORDER BY v.hora ASC
            """)
            ventas = db.execute(query_ventas, {"fecha": fecha_sel}).fetchall()
            
            import math
            
            for v in ventas:
                id_venta, cliente, metodo, total, id_trans = v
                
                # Obtener detalles de productos para esta venta
                query_detalles = text("""
                    SELECT pr.nombre, dv.cantidad
                    FROM detalle_venta dv
                    JOIN producto pr ON dv.id_producto = pr.id_producto
                    WHERE dv.id_venta = :id_venta
                """)
                detalles = db.execute(query_detalles, {"id_venta": id_venta}).fetchall()
                
                # Consolidar descripción de productos comprados
                prod_list = []
                for d in detalles:
                    prod_list.append(f"{int(d[1])}x {d[0]}")
                productos_str = ", ".join(prod_list)
                
                # Calcular cancelado_con y vuelto
                vuelto = 0.0
                cancelado_con = float(total)
                codigo_trans = "-"
                
                if "efectivo" in metodo.lower():
                    # Intentar parsear de id_trans si tiene formato CASH:recibido=...,vuelto=...
                    if id_trans and id_trans.startswith("CASH:recibido="):
                        try:
                            parts = id_trans.replace("CASH:recibido=", "").split(",vuelto=")
                            cancelado_con = float(parts[0])
                            vuelto = float(parts[1])
                        except Exception:
                            # Fallback a simulación
                            if total <= 10:
                                cancelado_con = 10.0
                            elif total <= 20:
                                cancelado_con = 20.0
                            elif total <= 50:
                                cancelado_con = 50.0
                            elif total <= 100:
                                cancelado_con = 100.0
                            elif total <= 200:
                                cancelado_con = 200.0
                            else:
                                cancelado_con = float(math.ceil(total / 100.0) * 100.0)
                            vuelto = cancelado_con - float(total)
                    else:
                        # Fallback simulación para registros cargados de CSV históricos
                        if total <= 10:
                            cancelado_con = 10.0
                        elif total <= 20:
                            cancelado_con = 20.0
                        elif total <= 50:
                            cancelado_con = 50.0
                        elif total <= 100:
                            cancelado_con = 100.0
                        elif total <= 200:
                            cancelado_con = 200.0
                        else:
                            cancelado_con = float(math.ceil(total / 100.0) * 100.0)
                        vuelto = cancelado_con - float(total)
                else:
                    # Pago por tarjeta, yape, plin
                    if id_trans:
                        codigo_trans = id_trans
                    vuelto = 0.0
                    cancelado_con = float(total)
                
                tabla.insert(
                    "", "end",
                    values=(
                        cliente,
                        productos_str,
                        f"${float(total):,.2f}",
                        metodo,
                        f"${cancelado_con:,.2f}",
                        f"${vuelto:,.2f}",
                        codigo_trans
                    )
                )
        except Exception as e:
            print(f"Error cargando reporte diario: {e}")
        finally:
            db.close()
            
        # Botón para cerrar ventana
        btn_cerrar = ctk.CTkButton(
            modal, text="Cerrar Reporte", width=200, height=36,
            fg_color="#d9534f", hover_color="#c9302c", font=ctk.CTkFont(size=12, weight="bold"),
            command=modal.destroy
        )
        btn_cerrar.pack(pady=15)

    def manual_importar_csv(self):
        from tkinter import filedialog
        import threading
        
        archivo_datos = filedialog.askopenfilename(
            title="Seleccionar Archivo de Ventas (CSV o Excel)",
            filetypes=[
                ("Archivos de Datos (CSV/Excel)", "*.csv *.xlsx *.xls"),
                ("Archivos CSV", "*.csv"),
                ("Archivos Excel", "*.xlsx *.xls")
            ]
        )
        if not archivo_datos:
            return
            
        # Crear una ventana flotante de "Cargando..."
        loading_win = ctk.CTkToplevel(self)
        loading_win.title("Cargando Datos")
        loading_win.geometry("350x150")
        loading_win.resizable(False, False)
        loading_win.configure(fg_color=COLOR_CREMA)
        loading_win.grab_set()
        
        lbl_msg = ctk.CTkLabel(
            loading_win, text="Procesando e Importando Datos...\nPor favor, espera.",
            font=ctk.CTkFont(family="Outfit", size=13, weight="bold"),
            text_color=COLOR_BARRA_LATERAL
        )
        lbl_msg.pack(expand=True)
        
        progress = ctk.CTkProgressBar(loading_win, width=280, fg_color="#e8ded2", progress_color=COLOR_TERRACOTA)
        progress.pack(pady=(0, 20))
        progress.configure(mode="indefinite")
        progress.start()
        
        def run_import():
            try:
                from importador import limpiar_y_llenar_db
                limpiar_y_llenar_db(custom_csv_path=archivo_datos)
                
                # Sincronizar de vuelta al hilo principal
                self.after(0, lambda: success_callback())
            except Exception as e:
                self.after(0, lambda: error_callback(str(e)))
                
        def success_callback():
            progress.stop()
            loading_win.destroy()
            self.cargar_datos_db()
            self.mostrar_vista(self.vista_activa)
            messagebox.showinfo("Éxito", "Datos cargados y base de datos inicializada correctamente.")
            
        def error_callback(err_msg):
            progress.stop()
            loading_win.destroy()
            messagebox.showerror("Error de Importación", f"No se pudo cargar el archivo.\nDetalles: {err_msg}")
            
        # Ejecutar en segundo plano para no congelar la GUI
        thread = threading.Thread(target=run_import, daemon=True)
        thread.start()

    def manual_refresh(self):
        self.cargar_datos_db()
        self.mostrar_vista(self.vista_activa)
        messagebox.showinfo("Datos Actualizados", "Se han sincronizado correctamente todos los datos desde la base de datos MySQL.")

    def abrir_modal_registrar_cliente(self):
        modal = ctk.CTkToplevel(self)
        modal.title("Registrar Cliente")
        modal.geometry("400x560")
        modal.resizable(False, False)
        modal.configure(fg_color=COLOR_CREMA)
        modal.grab_set()
        
        # Título
        lbl_title = ctk.CTkLabel(
            modal, text="Registrar Nuevo Cliente",
            font=ctk.CTkFont(family="Outfit", size=16, weight="bold"),
            text_color=COLOR_BARRA_LATERAL
        )
        lbl_title.pack(pady=(15, 10))
        
        # Campo Nombre
        lbl_nom = ctk.CTkLabel(modal, text="Nombre (Opcional):", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_BARRA_LATERAL)
        lbl_nom.pack(anchor="w", padx=40, pady=(2, 0))
        entry_nom = ctk.CTkEntry(modal, width=320, fg_color="#ffffff", border_color="#e8ded2", text_color=COLOR_BARRA_LATERAL, height=28)
        entry_nom.pack(padx=40, pady=(0, 6))
        
        # Campo Apellido
        lbl_ape = ctk.CTkLabel(modal, text="Apellido (Opcional):", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_BARRA_LATERAL)
        lbl_ape.pack(anchor="w", padx=40, pady=(2, 0))
        entry_ape = ctk.CTkEntry(modal, width=320, fg_color="#ffffff", border_color="#e8ded2", text_color=COLOR_BARRA_LATERAL, height=28)
        entry_ape.pack(padx=40, pady=(0, 6))
        
        # Campo DNI
        lbl_dni = ctk.CTkLabel(modal, text="DNI (Opcional):", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_BARRA_LATERAL)
        lbl_dni.pack(anchor="w", padx=40, pady=(2, 0))
        entry_dni = ctk.CTkEntry(modal, width=320, fg_color="#ffffff", border_color="#e8ded2", text_color=COLOR_BARRA_LATERAL, height=28)
        entry_dni.pack(padx=40, pady=(0, 6))
        
        # Campo Teléfono
        lbl_tel = ctk.CTkLabel(modal, text="Teléfono (Opcional):", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_BARRA_LATERAL)
        lbl_tel.pack(anchor="w", padx=40, pady=(2, 0))
        entry_tel = ctk.CTkEntry(modal, width=320, fg_color="#ffffff", border_color="#e8ded2", text_color=COLOR_BARRA_LATERAL, height=28)
        entry_tel.pack(padx=40, pady=(0, 6))
        
        # Dropdown Sexo
        lbl_sex = ctk.CTkLabel(modal, text="Sexo / Género:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_BARRA_LATERAL)
        lbl_sex.pack(anchor="w", padx=40, pady=(2, 0))
        combo_sex = ctk.CTkOptionMenu(
            modal, values=["Male", "Female"], width=320, height=28,
            fg_color="#ffffff", text_color=COLOR_BARRA_LATERAL,
            button_color=COLOR_TERRACOTA, button_hover_color=COLOR_BARRA_LATERAL
        )
        combo_sex.pack(padx=40, pady=(0, 6))
        
        # Dropdown Rango Etario (Edad)
        lbl_age = ctk.CTkLabel(modal, text="Rango Etario (Edad):", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_BARRA_LATERAL)
        lbl_age.pack(anchor="w", padx=40, pady=(2, 0))
        combo_age = ctk.CTkOptionMenu(
            modal, values=["Niño", "Joven", "Adulto", "Adulto Mayor"], width=320, height=28,
            fg_color="#ffffff", text_color=COLOR_BARRA_LATERAL,
            button_color=COLOR_TERRACOTA, button_hover_color=COLOR_BARRA_LATERAL
        )
        combo_age.pack(padx=40, pady=(0, 15))

        def guardar_cliente():
            nombre_val = entry_nom.get().strip() or None
            apellido_val = entry_ape.get().strip() or None
            dni_val = entry_dni.get().strip() or None
            telefono_val = entry_tel.get().strip() or None
            sexo_val = combo_sex.get()
            
            # Validaciones de DNI y Teléfono para admitir únicamente números
            if dni_val:
                if not dni_val.isdigit():
                    messagebox.showerror("Error de Validación", "El DNI debe contener únicamente dígitos numéricos.", parent=modal)
                    return
                if len(dni_val) > 15:
                    messagebox.showerror("Error de Validación", "El DNI no puede exceder los 15 caracteres.", parent=modal)
                    return
                    
            if telefono_val:
                if not telefono_val.isdigit():
                    messagebox.showerror("Error de Validación", "El número de teléfono debe contener únicamente dígitos numéricos.", parent=modal)
                    return
                if len(telefono_val) > 15:
                    messagebox.showerror("Error de Validación", "El número de teléfono no puede exceder los 15 caracteres.", parent=modal)
                    return
            
            rango_val = combo_age.get()
            if rango_val == "Niño":
                edad_val = 10
            elif rango_val == "Joven":
                edad_val = 20
            elif rango_val == "Adulto":
                edad_val = 40
            else:
                edad_val = 70
                
            db = SessionLocal()
            try:
                timestamp = datetime.datetime.now().strftime("%y%m%d%H%M%S")
                id_cliente = f"CLI-{timestamp}"
                
                db.execute(text("""
                    INSERT INTO cliente (id_cliente, nombre, apellido, dni, telefono, edad, id_sexo)
                    VALUES (:id, :nom, :ape, :dni, :tel, :ed, :sex)
                """), {
                    "id": id_cliente,
                    "nom": nombre_val,
                    "ape": apellido_val,
                    "dni": dni_val,
                    "tel": telefono_val,
                    "ed": edad_val,
                    "sex": sexo_val
                })
                db.commit()
                
                messagebox.showinfo("Éxito", "Cliente registrado correctamente.", parent=modal)
                modal.destroy()
                
                self.cargar_datos_db()
                self.actualizar_combos_pos(select_client_id=id_cliente)
            except Exception as e:
                db.rollback()
                messagebox.showerror("Error", f"No se pudo registrar el cliente. Detalles: {e}", parent=modal)
            finally:
                db.close()

        btn_save = ctk.CTkButton(
            modal, text="Guardar Cliente", width=320, height=36,
            fg_color=COLOR_TERRACOTA, hover_color="#1e532f", font=ctk.CTkFont(size=12, weight="bold"),
            command=guardar_cliente
        )
        btn_save.pack(pady=5)

        btn_cerrar = ctk.CTkButton(
            modal, text="Cerrar Ventana", width=320, height=36,
            fg_color="#d9534f", hover_color="#c9302c", font=ctk.CTkFont(size=12, weight="bold"),
            command=modal.destroy
        )
        btn_cerrar.pack(pady=5)

    def abrir_modal_buscar_cliente(self):
        modal = ctk.CTkToplevel(self)
        modal.title("Buscar Cliente")
        modal.geometry("500x450")
        modal.resizable(False, False)
        modal.configure(fg_color=COLOR_CREMA)
        modal.grab_set()
        
        # Título
        lbl_title = ctk.CTkLabel(
            modal, text="Buscador de Clientes",
            font=ctk.CTkFont(family="Outfit", size=16, weight="bold"),
            text_color=COLOR_BARRA_LATERAL
        )
        lbl_title.pack(pady=(20, 10))
        
        # Buscador input
        entry_buscar = ctk.CTkEntry(
            modal, placeholder_text="Escribe nombre, apellido, DNI, teléfono o ID...",
            width=440, fg_color="#ffffff", border_color="#e8ded2", text_color=COLOR_BARRA_LATERAL
        )
        entry_buscar.pack(padx=30, pady=(0, 15))
        
        # Scrollable Frame for search results
        scroll_resultados = ctk.CTkScrollableFrame(
            modal, width=420, height=280, fg_color="#ffffff", border_width=1, border_color="#e8ded2"
        )
        scroll_resultados.pack(padx=30, pady=5)
        
        def filtrar_clientes(*args):
            texto = entry_buscar.get().strip().lower()
            # Limpiar
            for widget in scroll_resultados.winfo_children():
                widget.destroy()
                
            if not texto:
                # Si el buscador está vacío, mostramos un mensaje instructivo
                lbl_vacio = ctk.CTkLabel(
                    scroll_resultados, text="Ingresa un término de búsqueda para comenzar...",
                    font=ctk.CTkFont(size=12, slant="italic"), text_color=COLOR_GRIS
                )
                lbl_vacio.pack(pady=40)
                return
                
            filtrados = []
            for c in self.clientes_db:
                nom = (c.get("nombre") or "").lower()
                ape = (c.get("apellido") or "").lower()
                tel = (c.get("telefono") or "").lower()
                cid = str(c.get("id_cliente")).lower()
                
                if (texto in nom or texto in ape or texto in tel or texto in cid):
                    filtrados.append(c)
                    if len(filtrados) >= 30: # Límite estricto de 30 para rendimiento óptimo
                        break
                        
            if not filtrados:
                lbl_vacio = ctk.CTkLabel(
                    scroll_resultados, text="No se encontraron clientes coincidentes.",
                    font=ctk.CTkFont(size=12, slant="italic"), text_color=COLOR_GRIS
                )
                lbl_vacio.pack(pady=20)
                return
                
            for c in filtrados:
                # Frame para cada fila de cliente
                row_frame = ctk.CTkFrame(scroll_resultados, fg_color="transparent", height=45)
                row_frame.pack(fill="x", pady=2)
                
                nom_mostrar = c.get('nombre') if c.get('nombre') is not None else "Cliente"
                ape_mostrar = f" {c.get('apellido')}" if c.get('apellido') is not None else ""
                tel_mostrar = f" | Tel: {c.get('telefono')}" if c.get('telefono') else ""
                
                lbl_info = ctk.CTkLabel(
                    row_frame, text=f"{nom_mostrar}{ape_mostrar} (ID: {c.get('id_cliente')}){tel_mostrar}",
                    font=ctk.CTkFont(size=11), text_color=COLOR_BARRA_LATERAL,
                    anchor="w"
                )
                lbl_info.pack(side="left", fill="x", expand=True, padx=5)
                
                def seleccionar_c(c_obj=c):
                    self.actualizar_combos_pos(select_client_id=c_obj.get('id_cliente'))
                    modal.destroy()
                    
                btn_sel = ctk.CTkButton(
                    row_frame, text="Seleccionar", width=80, height=26,
                    fg_color=COLOR_TERRACOTA, hover_color="#1e532f", font=ctk.CTkFont(size=11, weight="bold"),
                    command=seleccionar_c
                )
                btn_sel.pack(side="right", padx=5)
                
        # Vincular escritura
        entry_buscar.bind("<KeyRelease>", filtrar_clientes)
        
        # Cargar mensaje inicial instructivo
        filtrar_clientes()
        entry_buscar.focus()

        # Botón para cerrar ventana
        btn_cerrar = ctk.CTkButton(
            modal, text="Cerrar Ventana", width=440, height=36,
            fg_color="#d9534f", hover_color="#c9302c", font=ctk.CTkFont(size=12, weight="bold"),
            command=modal.destroy
        )
        btn_cerrar.pack(pady=10)

    def abrir_modal_nuevo_producto(self):
        self.modal_nuevo = ctk.CTkToplevel(self)
        self.modal_nuevo.title("Nuevo Producto")
        self.modal_nuevo.geometry("450x520")
        self.modal_nuevo.resizable(False, False)
        self.modal_nuevo.configure(fg_color=COLOR_CREMA)
        self.modal_nuevo.grab_set() # Bloquear ventana principal
        
        lbl_title = ctk.CTkLabel(
            self.modal_nuevo, text="Registrar Nuevo Producto", 
            font=ctk.CTkFont(family="Outfit", size=18, weight="bold"),
            text_color=COLOR_BARRA_LATERAL
        )
        lbl_title.pack(pady=20)
        
        frame_form = ctk.CTkFrame(self.modal_nuevo, fg_color="transparent")
        frame_form.pack(fill="both", expand=True, padx=30)
        
        # SKU
        lbl_sku = ctk.CTkLabel(frame_form, text="SKU / Código:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_GRIS)
        lbl_sku.pack(anchor="w", pady=(5, 2))
        self.new_sku = ctk.CTkEntry(frame_form, placeholder_text="Ej: SKU-0080")
        self.new_sku.pack(fill="x")
        
        # Nombre
        lbl_nom = ctk.CTkLabel(frame_form, text="Nombre del Producto:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_GRIS)
        lbl_nom.pack(anchor="w", pady=(10, 2))
        self.new_nombre = ctk.CTkEntry(frame_form, placeholder_text="Ej: Pan integral")
        self.new_nombre.pack(fill="x")
        
        # Categoría
        lbl_cat = ctk.CTkLabel(frame_form, text="Categoría:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_GRIS)
        lbl_cat.pack(anchor="w", pady=(10, 2))
        
        db = SessionLocal()
        cats = db.execute(text("SELECT id_categoria, nombre FROM categoria")).fetchall()
        units = db.execute(text("SELECT id_unidad_medida, nombre, abreviatura FROM unidad_medida")).fetchall()
        db.close()
        
        self.cat_map = {r[1]: r[0] for r in cats}
        cat_values = list(self.cat_map.keys())
        
        self.new_cat = ctk.CTkOptionMenu(
            frame_form, values=cat_values,
            fg_color=COLOR_BARRA_LATERAL, button_color=COLOR_BARRA_LATERAL, button_hover_color=COLOR_TERRACOTA,
            dropdown_fg_color=COLOR_BARRA_LATERAL, dropdown_hover_color=COLOR_TERRACOTA
        )
        self.new_cat.pack(fill="x")
        if cat_values:
            self.new_cat.set(cat_values[0])

        # Unidad de Medida
        lbl_um = ctk.CTkLabel(frame_form, text="Unidad de Medida:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_GRIS)
        lbl_um.pack(anchor="w", pady=(10, 2))
        
        self.unit_map = {f"{r[1]} ({r[2]})": r[0] for r in units}
        unit_values = list(self.unit_map.keys())
        
        self.new_unit = ctk.CTkOptionMenu(
            frame_form, values=unit_values,
            fg_color=COLOR_BARRA_LATERAL, button_color=COLOR_BARRA_LATERAL, button_hover_color=COLOR_TERRACOTA,
            dropdown_fg_color=COLOR_BARRA_LATERAL, dropdown_hover_color=COLOR_TERRACOTA
        )
        self.new_unit.pack(fill="x")
        if unit_values:
            self.new_unit.set(unit_values[0])
            
        # Precio
        lbl_pr = ctk.CTkLabel(frame_form, text="Precio Unitario ($):", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_GRIS)
        lbl_pr.pack(anchor="w", pady=(10, 2))
        self.new_precio = ctk.CTkEntry(frame_form, placeholder_text="Ej: 1.50")
        self.new_precio.pack(fill="x")
        
        # Stock
        lbl_st = ctk.CTkLabel(frame_form, text="Stock Inicial:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_GRIS)
        lbl_st.pack(anchor="w", pady=(10, 2))
        self.new_stock = ctk.CTkEntry(frame_form, placeholder_text="Ej: 50.0")
        self.new_stock.pack(fill="x")
        
        # Botones
        btn_save = ctk.CTkButton(
            self.modal_nuevo, text="Guardar Producto", fg_color=COLOR_TERRACOTA, hover_color="#1e532f",
            font=ctk.CTkFont(size=13, weight="bold"), height=36,
            command=self.new_producto_wrapper
        )
        btn_save.pack(pady=25)

    def new_producto_wrapper(self):
        # Evitar NameError o colisiones al guardar
        self.guardar_nuevo_producto()

    def guardar_nuevo_producto(self):
        sku = self.new_sku.get().strip()
        nombre = self.new_nombre.get().strip()
        cat_name = self.new_cat.get()
        precio_str = self.new_precio.get().strip()
        stock_str = self.new_stock.get().strip()
        
        if not sku or not nombre or not precio_str or not stock_str:
            messagebox.showerror("Campos Incompletos", "Por favor completa todos los campos del formulario.")
            return
            
        try:
            precio = float(precio_str)
            stock = float(stock_str)
            if precio < 0 or stock < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Valores Inválidos", "Precio y stock deben ser números positivos.")
            return
            
        id_categoria = self.cat_map.get(cat_name)
        if not id_categoria:
            messagebox.showerror("Error de Categoría", "Categoría no válida.")
            return
            
        unit_name = self.new_unit.get()
        id_unidad_medida = self.unit_map.get(unit_name, 'UN')
            
        db = SessionLocal()
        try:
            # Generar ID único de producto
            last_id_num = db.execute(text("SELECT COUNT(*) FROM producto")).scalar() or 0
            id_producto = f"PROD-{last_id_num + 1:04d}"
            
            # Unidad de medida seleccionada
            db.execute(
                text("""
                    INSERT INTO producto (id_producto, sku, nombre, descripcion, precio_unitario, stock, id_categoria, id_unidad_medida) 
                    VALUES (:id, :sku, :nom, :desc, :pr, :st, :cat, :um)
                """),
                {"id": id_producto, "sku": sku, "nom": nombre, "desc": "Producto agregado manualmente", "pr": precio, "st": stock, "cat": id_categoria, "um": id_unidad_medida}
            )
            db.commit()
            messagebox.showinfo("Éxito", f"Producto '{nombre}' agregado exitosamente.")
            self.modal_nuevo.destroy()
            
            # Sincronizar cache y tabla
            self.cargar_datos_db()
            self.actualizar_tabla_inventario()
            self.actualizar_pos_catalog(rebuild=True)
        except Exception as e:
            db.rollback()
            messagebox.showerror("Error al guardar", f"No se pudo registrar el producto en la BD. Detalles: {e}")
        finally:
            db.close()

    def eliminar_producto(self):
        if not self.selected_prod_id:
            messagebox.showwarning("Selección Requerida", "Selecciona un producto de la tabla para eliminarlo.")
            return
            
        p = next((prod for prod in self.productos_db if prod["id_producto"] == self.selected_prod_id), None)
        if not p:
            return
            
        confirm = messagebox.askyesno(
            "Confirmar Eliminación", 
            f"¿Estás seguro de que deseas eliminar permanentemente el producto '{p['nombre']}'?\n\n"
            f"Nota: Si tiene ventas asociadas, no se podrá eliminar debido a restricciones de base de datos."
        )
        if not confirm:
            return
            
        db = SessionLocal()
        try:
            db.execute(text("DELETE FROM producto WHERE id_producto = :id"), {"id": self.selected_prod_id})
            db.commit()
            messagebox.showinfo("Eliminado", f"El producto '{p['nombre']}' fue eliminado exitosamente.")
            
            # Reset selección
            self.lbl_edit_name.configure(text="Producto no seleccionado")
            self.entry_precio.delete(0, "end")
            self.entry_stock.delete(0, "end")
            self.selected_prod_id = None
            
            self.cargar_datos_db()
            self.actualizar_tabla_inventario()
            self.actualizar_pos_catalog(rebuild=True)
        except Exception as e:
            db.rollback()
            messagebox.showerror(
                "Error al eliminar", 
                f"No se pudo eliminar el producto. Esto sucede si el producto ya fue vendido y tiene detalles de venta asociados.\n\nDetalles: {e}"
            )
        finally:
            db.close()


if __name__ == "__main__":
    app = TiendaApp()
    # Ejecutar la ventana principal
    app.mainloop()
