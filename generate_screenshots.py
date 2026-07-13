import os
import time
import subprocess
import threading
from interfaz import TiendaApp, SessionLocal
import customtkinter as ctk

class ScreenshotApp(TiendaApp):
    def __init__(self):
        super().__init__()
        # Programar la toma de capturas después de que la ventana se haya mapeado
        self.after(2000, self.iniciar_capturas)
        
    def iniciar_capturas(self):
        # Crear un hilo para que no congele el bucle de eventos de tkinter
        t = threading.Thread(target=self.take_all_screenshots)
        t.daemon = True
        t.start()
        
    def take_all_screenshots(self):
        os.makedirs("assets/screenshots", exist_ok=True)
        vistas = ["dashboard", "caja", "inventario", "consultas", "reportes"]
        
        # Esperar un poco a que todo se cargue inicialmente
        time.sleep(1.5)
        
        for vista in vistas:
            print(f"[*] Cambiando a vista: {vista}")
            # Ejecutar el cambio de pestaña en el hilo principal
            self.after(0, lambda v=vista: self.mostrar_vista(v))
            time.sleep(1.5)  # Esperar a que se actualicen los datos y renderice
            
            if vista == "consultas":
                # Tomar captura para cada uno de los 5 criterios
                for crit in range(1, 6):
                    print(f"[*] Seleccionando criterio: {crit}")
                    self.after(0, lambda c=crit: self.seleccionar_criterio(c))
                    time.sleep(1.5)
                    out_path = f"assets/screenshots/vista_consultas_criterio_{crit}.png"
                    print(f"[*] Tomando captura: {out_path}")
                    subprocess.run([
                        "import", "-window", "tiendaPanDulce - Panel de Administración & POS",
                        out_path
                    ])
            else:
                out_path = f"assets/screenshots/vista_{vista}.png"
                print(f"[*] Tomando captura: {out_path}")
                subprocess.run([
                    "import", "-window", "tiendaPanDulce - Panel de Administración & POS",
                    out_path
                ])
                
        print("[+] Todas las capturas de pantalla han sido generadas.")
        # Cerrar la aplicación en el hilo principal
        self.after(0, self.destroy)

if __name__ == "__main__":
    app = ScreenshotApp()
    app.mainloop()
