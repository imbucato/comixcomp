"""Conversione degli archivi CBR/CBZ condivisa dalle due interfacce."""
import os
import sys
import tempfile
import zipfile
from multiprocessing import Pool

import rarfile
from PIL import Image, ImageFile

ImageFile.LOAD_TRUNCATED_IMAGES = True

#Definisco il percorso dell'eseguibile unrar.exe indispensabile per il funziomanento del modulo python 'rarfile'
if sys.platform.startswith('win'):
    rarfile.UNRAR_TOOL = r'UnRAR.exe'

#Funzione per riconoscere se un file è un archivio ZIP indipendemente dall'estensione
def is_zip_file(filename):
    try:
        with zipfile.ZipFile(filename) as zip_file:
            return True
    except zipfile.BadZipFile:
        return False

#Funzione per riconoscere se un file è un archivio RAR indipendemente dall'estensione
def is_rar_file(filename):
    try:
        with rarfile.RarFile(filename) as rar_file:
            return True
    except rarfile.NotRarFile:
        return False

def elabora_immagine(max_size, dpi, jpg_quality, color_bits,new_temp_dir, pagine, pagina, file):
    
    nome_immagine_senza_estensione = os.path.splitext(os.path.basename(file))[0]
    pagina = pagina + 1
    
    output_image_path_jpg = os.path.join(new_temp_dir, nome_immagine_senza_estensione + '.jpg')
    output_image_path_png = os.path.join(new_temp_dir, nome_immagine_senza_estensione + '.png')

    img = Image.open(file)

    #Se la dimensione del lato lungo inserita dall'utente è minore della dimensione originale l'immagine viene scalata                
    if max(img.size) > max_size:
        scale_factor = max_size / max(img.size)
        new_size = tuple(int(x * scale_factor) for x in img.size)
        img = img.resize(new_size, Image.LANCZOS)

    #if img.info['dpi'] < dpi: dpi=img.info['dpi']

    #Determinazione del compression level per il salvataggio in PNG
    comp_level_png = int((100-jpg_quality)/10)
    if comp_level_png == 10: comp_level_png=9

    #Se è stata selezionata la modalità "bianco e nero" vengono lasciate a colori solo prima, seconda, terza e quarta di copertina
    #Le altre immagini vengono convertite in scala di grigi ad 8 tonalità
    if color_bits=='B/N' and 2 < pagina < pagine - 1 and img.mode != '1':
        if img.mode != 'P' or img.getcolors(maxcolors=256) is None:
            img = img.convert('L')
            img = img.quantize(8)

    #Se l'immagine è in b/n, scala di grigi o modalità Palette viene salvata in PNG               
    if img.mode == '1' or img.mode == 'P' or img.mode == 'L':
        img.save(output_image_path_png, format="PNG", dpi=(dpi, dpi), compress_level=comp_level_png) 
    #Altrimenti viene convertita in RBA (nel caso in cui sia in RGBA) e salvata in JPEG
    else:
        if img.mode == "RGBA" : 
            img=img.convert("RGB")
        img.save(output_image_path_jpg, 'JPEG', dpi=(dpi, dpi), quality=jpg_quality)


def compress_cb(input_file, output_file, max_size, dpi, jpg_quality, color_bits, print_status):
    if is_rar_file(input_file):
        archive = rarfile.RarFile
        print_status("Archivio di tipo RAR")
    elif is_zip_file(input_file):
        archive = zipfile.ZipFile
        print_status("Archivio di tipo ZIP")
    else:
        print_status("Archivio non corretto o non supportato")
        return

    with tempfile.TemporaryDirectory() as temp_dir, tempfile.TemporaryDirectory() as new_temp_dir:
        print_status("Scompattazione archivio")
        with archive(input_file, "r") as af:
            af.extractall(temp_dir)

        lista_file = []
        for root, dirs, files in os.walk(temp_dir):
            dirs[:] = [d for d in dirs if d != "__MACOSX"]
            print_status("Modifica immagini")
            for file in files:
                if file.startswith("._"):
                    continue
                if file.lower().endswith((".jpg", ".jpeg", ".png")):
                    lista_file.append(os.path.join(root, file))

        pagine = len(lista_file) + 1
        with Pool() as pool:
            pool.starmap(elabora_immagine, [
                (max_size, dpi, jpg_quality, color_bits, new_temp_dir, pagine, i, file)
                for i, file in enumerate(lista_file)
            ])

        print_status("Ricreazione archivio compresso")
        with zipfile.ZipFile(output_file, "w", zipfile.ZIP_DEFLATED) as out_zip:
            for file in os.listdir(new_temp_dir):
                out_zip.write(os.path.join(new_temp_dir, file), arcname=file)

    print_status("Fine compressione")
