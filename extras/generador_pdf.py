import os
import sys
import zlib
import base64
import urllib.request
import subprocess

# Asegurar que las dependencias necesarias están instaladas en el entorno
try:
    from PIL import Image
except ImportError:
    print("[*] Instalando Pillow para la conversión a PDF...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pillow"])
    from PIL import Image

def plantuml_encode(text):
    """Codifica el texto PlantUML usando zlib deflate y base64 adaptado."""
    utf8_data = text.encode('utf-8')
    # Comprimir usando deflate (sin cabecera zlib, wbits=-15)
    compressor = zlib.compressobj(zlib.Z_DEFAULT_COMPRESSION, zlib.DEFLATED, -15)
    compressed_data = compressor.compress(utf8_data) + compressor.flush()
    
    # Mapeo de caracteres personalizado de PlantUML
    standard_b64 = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    plantuml_b64 = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"
    translation = bytes.maketrans(standard_b64, plantuml_b64)
    
    encoded = base64.b64encode(compressed_data).translate(translation)
    return encoded.decode('utf-8')

def main():
    md_file = "seudocodigo.md"
    temp_png = "temp_diagrama.png"
    output_pdf = "seudocodigo.pdf"
    
    if not os.path.exists(md_file):
        print(f"[!] Error: No se encontró el archivo '{md_file}'.")
        sys.exit(1)
        
    print(f"[*] Leyendo '{md_file}'...")
    with open(md_file, "r", encoding="utf-8") as f:
        content = f.read()
        
    # Extraer el contenido entre @startuml y @enduml
    start_tag = "@startuml"
    end_tag = "@enduml"
    
    start_idx = content.find(start_tag)
    end_idx = content.find(end_tag)
    
    if start_idx == -1 or end_idx == -1:
        print("[!] Error: No se encontró un bloque PlantUML válido (@startuml ... @enduml).")
        sys.exit(1)
        
    uml_code = content[start_idx:end_idx + len(end_tag)]
    
    print("[*] Codificando diagrama para el servidor de PlantUML...")
    encoded_uml = plantuml_encode(uml_code)
    url = f"http://www.plantuml.com/plantuml/png/{encoded_uml}"
    
    print(f"[*] Descargando diagrama renderizado desde el servidor...")
    try:
        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3'}
        )
        with urllib.request.urlopen(req) as response, open(temp_png, "wb") as out_file:
            out_file.write(response.read())
    except Exception as e:
        print(f"[!] Error al descargar el diagrama: {e}")
        sys.exit(1)
        
    print("[*] Convirtiendo diagrama a PDF...")
    try:
        img = Image.open(temp_png)
        # Convertir a RGB para asegurar compatibilidad de guardado en PDF
        rgb_img = img.convert("RGB")
        rgb_img.save(output_pdf, "PDF")
        print(f"[+] ¡PDF generado exitosamente en: '{output_pdf}'!")
    except Exception as e:
        print(f"[!] Error durante la conversión a PDF: {e}")
    finally:
        # Limpiar archivo temporal
        if os.path.exists(temp_png):
            os.remove(temp_png)

if __name__ == "__main__":
    main()
