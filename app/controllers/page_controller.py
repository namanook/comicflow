from typing import Dict, Any, List
from app.services.mongo_service import MongoService
from app.services.s3_service import S3Service
from app.models.project import PageLayout
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from PIL import Image
from io import BytesIO
import requests
import math

class PageController:
    def __init__(self):
        self.mongo = MongoService()
        self.s3 = S3Service()

    def layout_and_stitch(self, project_id: str, panels_per_page: int = 4) -> Dict[str, Any]:
        project = self.mongo.get_project(project_id)
        panels = project.get("panels", [])
        if not panels:
            return {"error": "no_panels"}

        pages: List[PageLayout] = []
        total_pages = math.ceil(len(panels) / panels_per_page)

        buf = BytesIO()
        c = canvas.Canvas(buf, pagesize=A4)
        width, height = A4
        
        # --- Add Cover Page ---
        cover = project.get("cover")
        if cover and cover.get("image_url"):
            try:
                resp = requests.get(cover["image_url"])
                if resp.status_code == 200:
                    img_bytes = BytesIO(resp.content)
                    img = Image.open(img_bytes)
                    
                    # Resize to fit A4 (keep aspect ratio or fill?)
                    # Covers are usually full bleed. Let's fill.
                    iw, ih = img.size
                    aspect = iw / ih
                    
                    # Draw full page
                    from reportlab.lib.utils import ImageReader
                    c.drawImage(ImageReader(img_bytes), 0, 0, width=width, height=height)
                    c.showPage()
            except Exception as e:
                print(f"Error adding cover to PDF: {e}")

        index = 0
        for page_num in range(1, total_pages + 1):
            subset = panels[index:index+panels_per_page]
            index += panels_per_page

            cols = 2
            rows = 2
            cell_w = width / cols
            cell_h = height / rows

            page_panel_ids = []
            for i, p in enumerate(subset):
                row = i // cols
                col = i % cols
                x = col * cell_w
                y = height - (row + 1) * cell_h

                resp = requests.get(p["image_url"])
                img_bytes = BytesIO(resp.content)
                img = Image.open(img_bytes)
                img.thumbnail((cell_w, cell_h))
                temp = BytesIO()
                img.save(temp, format="PNG")
                temp.seek(0)
                from reportlab.lib.utils import ImageReader
                c.drawImage(ImageReader(temp), x, y, width=img.width, height=img.height)

                # --- Draw Dialogue Box ---
                # Find dialogue from script
                # (Optimization: Create map outside loop, but list is small)
                script = project.get("script", [])
                dialogue = ""
                for sp in script:
                    if sp.get("panel_id") == p["panel_id"]:
                         dialogue = sp.get("dialogue", "")
                         break
                
                if dialogue:
                    # Simple Text Wrap and Box
                    import textwrap
                    d_lines = textwrap.wrap(dialogue, width=25)
                    line_height = 12
                    box_h = len(d_lines) * line_height + 10
                    box_w = 160 # Approx
                    
                    # Position: Top Left relative to image
                    bx = x + 20
                    by = y + img.height - box_h - 20
                    
                    # Draw White Box
                    c.setFillColorRGB(1, 1, 1) # White
                    c.setStrokeColorRGB(0, 0, 0) # Black
                    c.roundRect(bx, by, box_w, box_h, 5, fill=1, stroke=1)
                    
                    # Draw Text
                    c.setFillColorRGB(0, 0, 0)
                    c.setFont("Helvetica", 10)
                    ty = by + box_h - 15
                    for line in d_lines:
                         c.drawString(bx + 5, ty, line)
                         ty -= line_height

                page_panel_ids.append(p["panel_id"])

            c.showPage()
            pages.append(PageLayout(page_number=page_num, panel_ids=page_panel_ids).__dict__)

        c.save()
        buf.seek(0)

        pdf_bytes = buf.getvalue()
        pdf_url = self.s3.upload_pdf(pdf_bytes, project_id, "comic.pdf")

        self.mongo.update_project(project_id, {"pages": pages, "status": "pdf_ready", "pdf_url": pdf_url})
        self.mongo.append_chat(project_id, {
            "role": "assistant",
            "content": "Comic book pages stitched into PDF.",
            "step": "pages",
            "attachments": [{"type": "pdf", "url": pdf_url}]
        })
        return {"project_id": project_id, "pages": pages, "pdf_url": pdf_url}
