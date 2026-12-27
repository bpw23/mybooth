from pathlib import Path

from PIL import Image, ImageFont, ImageDraw
import piexif
import os
import datetime
from mybooth.utils import path_to_usb_drive


BASE_DIR = Path(__file__).resolve().parent.parent

      
def process_pic(path_to_pics, pic_file, logger, pic_nr, config):
    if not os.path.isfile(pic_file):
        logger.error("PROCESS: Error: Image file did not arrive from camera")
        return ""

    # company logo (optional: empty string means no logo)
    logo_name = str(config.get('image_logo', 'logo.jpg') or '').strip()
    logo = None
    if logo_name and logo_name.lower() not in ('none', 'kein logo'):
        logo_path = str(BASE_DIR / "images" / "logos" / logo_name)
        if not os.path.isfile(logo_path):
            logo_path = str(BASE_DIR / "images" / logo_name)
        if os.path.isfile(logo_path):
            with Image.open(logo_path) as logo_src:
                logo = logo_src.convert("RGBA")
            datas = logo.getdata()
            newData = []
            for item in datas:
                if item[0] == 255 and item[1] == 255 and item[2] == 255:
                    newData.append((255, 255, 255, 10))
                else:
                    newData.append(item)
            logo.putdata(newData)
    
    # picture
    with Image.open(pic_file) as img_src:
        img = img_src.convert("RGB")
    img_w, img_h = img.size
    
    # background
    background = Image.new('RGB', (img_w+100, img_h+330), (255, 255, 255))
    bg_w, bg_h = background.size
    
    # offset of picture on background 
    offset = ((bg_w - img_w) // 2, 50)
    background.paste(img, offset)
    
    # offset of logo on background (clamp/fit into footer if configured coordinates exceed canvas, e.g. demo images)
    footer_top = offset[1] + img_h
    footer_h = max(1, bg_h - footer_top)
    if logo is not None:
        logo_x = int(config.get('image_logo_x', 2000))
        logo_y = int(config.get('image_logo_y', 1960))
        draw_logo = logo
        if logo_x >= bg_w - 20 or logo_y >= bg_h - 20:
            max_lw = max(40, int(bg_w * 0.25))
            max_lh = max(40, int(footer_h * 0.80))
            lw, lh = draw_logo.size
            if lw > 0 and lh > 0:
                ratio = min(max_lw / lw, max_lh / lh, 1.0)
                if ratio < 1.0:
                    draw_logo = draw_logo.resize(
                        (max(1, int(lw * ratio)), max(1, int(lh * ratio))),
                        getattr(Image, 'LANCZOS', Image.BICUBIC),
                    )
            logo_x = bg_w - draw_logo.size[0] - 50
            logo_y = footer_top + (footer_h - draw_logo.size[1]) // 2
        background.paste(draw_logo, (logo_x, logo_y), draw_logo)
    
    # add text
    draw = ImageDraw.Draw(background)
    font_size = int(config.get('image_text_font_size', 100))
    text_x = int(config.get('image_text_x', 800))
    text_y = int(config.get('image_text_y', 2050))
    text_value = config.get('image_text', '')
    if text_x >= bg_w - 20 or text_y >= bg_h - 20:
        font_size = max(24, min(font_size, int(footer_h * 0.48)))
        text_x = 60
        text_y = footer_top + (footer_h - font_size) // 2
    font = ImageFont.truetype(str(BASE_DIR / "fonts" / config.get('image_text_font', 'DancingScript-Bold.ttf')),
                              font_size)
    text_color = tuple(config.get('image_text_color', [179, 161, 85, 255]))
    if len(text_color) > 3:
        text_color = text_color[:3]
    draw.text((text_x, text_y), text_value, font=font, fill=text_color)
    pic_time = datetime.datetime.now()    
    
    # save to usb drive if writable, otherwise fall back to internal memory
    usb_drive = path_to_usb_drive()
    candidate_bases = [usb_drive, path_to_pics] if usb_drive else [path_to_pics]
    pic_name_and_path = ""
    for index, base_output_dir in enumerate(candidate_bases):
        output_dir = os.path.normpath(os.path.join(base_output_dir, pic_time.strftime("%d.%m.%y")))
        if config.get("pic_save_filename_as_nr", False):
            filename = "Prinsenhof-" + str(pic_nr) + ".jpg"
        else:
            filename = "Prinsenhof-" + pic_time.strftime("%H%M%S") + ".jpg"
        candidate_path = os.path.normpath(os.path.join(output_dir, filename))
        try:
            os.makedirs(output_dir, exist_ok=True)
            logger.info("PROCESS: Pic: " + candidate_path)
            background.save(candidate_path, "JPEG", quality=85, optimize=True, progressive=True)
            pic_name_and_path = candidate_path
            break
        except OSError as exc:
            if index + 1 < len(candidate_bases):
                logger.warning(
                    f"PROCESS: Could not save to {candidate_path} ({exc}); falling back to internal storage"
                )
            else:
                raise
    
    # write exif into file
    write_exif(pic_name_and_path, 0, "000", logger)
    return pic_name_and_path
      
      
def write_exif(filename, capture_nbr, pic_id, logger):
	"""Adding Exif data to image files
	"""
	tmp_filename = None
	try:
		with Image.open(filename) as im:
			im.load()
			im_copy = im.copy()
		exif_dict = piexif.load(filename)
		# process im and exif_dict...
		w, h = im_copy.size
		exif_dict["0th"][piexif.ImageIFD.XResolution] = (w, 1)
		exif_dict["0th"][piexif.ImageIFD.YResolution] = (h, 1)
		exif_dict["0th"][piexif.ImageIFD.Model] = "Fotobox vom Prinsenhof"
		exif_dict["0th"][piexif.ImageIFD.Make] = "Prinsenhof"
		exif_dict["0th"][piexif.ImageIFD.Software] = "pibooth"
		exif_dict["0th"][piexif.ImageIFD.ImageDescription] = "Ein Foto aus der Fotobooth vom Prinsenhof in Porta Westfalica"
		exif_dict["0th"][piexif.ImageIFD.DocumentName] = "Fotobox Image"
		exif_dict["0th"][piexif.ImageIFD.Artist] = "bpw23"
		exif_dict["0th"][piexif.ImageIFD.HostComputer] = "www.prinsenhof.de"
		exif_dict["0th"][piexif.ImageIFD.ImageNumber] = capture_nbr
		exif_dict["0th"][piexif.ImageIFD.Copyright] = "www.prinsenhof.de"
		exif_dict["Exif"][piexif.ExifIFD.ImageUniqueID] = str(pic_id)
		exif_dict["Exif"][piexif.ExifIFD.CameraOwnerName] = "Prinsenhof"
		exif_dict["GPS"][piexif.GPSIFD.GPSLatitudeRef] = "N"
		exif_dict["GPS"][piexif.GPSIFD.GPSLongitudeRef] = "O"		
		#exif_dict["GPS"][piexif.ImageIFD.GPSLatitude] = ()
		#exif_dict["GPS"][piexif.ImageIFD.GPSLongitude] = ()	
		exif_bytes = piexif.dump(exif_dict)
		logger.info("EXIF: adding metadata to image file")
		tmp_filename = filename + ".tmp"
		im_copy.save(tmp_filename, "jpeg", exif=exif_bytes)
		os.replace(tmp_filename, filename)
		tmp_filename = None
	except Exception as e:
		logger.warning(f"EXIF: couldn't add exif informations to picture [{e}]")
	finally:
		if tmp_filename and os.path.exists(tmp_filename):
			try:
				os.remove(tmp_filename)
			except OSError:
				pass
    
