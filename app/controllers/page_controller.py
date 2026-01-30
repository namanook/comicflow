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
        
        # Tracking physical page numbers (including cover)
        current_physical_page = 1
        
        # --- Add Cover Page ---
        cover = project.get("cover")
        if cover and cover.get("image_url"):
            try:
                # ✅ Robust: Added timeout and status check
                resp = requests.get(cover["image_url"], timeout=30)
                if resp.status_code == 200:
                    img_bytes = BytesIO(resp.content)
                    img = Image.open(img_bytes)
                    
                    # Resize to fit A4
                    iw, ih = img.size
                    
                    # Draw full page
                    from reportlab.lib.utils import ImageReader
                    c.drawImage(ImageReader(img_bytes), 0, 0, width=width, height=height)
                    c.showPage()
                    current_physical_page += 1
            except Exception as e:
                print(f"Error adding cover to PDF: {e}")

        index = 0
        for _ in range(total_pages):
            subset = panels[index:index+panels_per_page]
            index += panels_per_page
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
            pages.append(PageLayout(page_number=current_physical_page, panel_ids=page_panel_ids).__dict__)
            current_physical_page += 1

        c.save()
        buf.seek(0)

        pdf_bytes = buf.getvalue()
        pdf_url = self.s3.upload_pdf(pdf_bytes, filename=f"comic_{project_id}")

        self.mongo.update_project(project_id, {"pages": pages, "status": "pdf_ready", "pdf_url": pdf_url})
        self.mongo.append_chat(project_id, {
            "role": "assistant",
            "content": "Comic book pages stitched into PDF.",
            "step": "pages",
            "attachments": [{"type": "pdf", "url": pdf_url}]
        })
        return {"project_id": project_id, "pages": pages, "pdf_url": pdf_url}

    def generate_pdf_async(self, project_id: str) -> Dict[str, Any]:
        """Start async PDF generation - returns immediately"""
        import threading
        
        # Update project status
        self.mongo.update_project(project_id, {"pdf_status": "generating"})
        
        # Start background thread
        thread = threading.Thread(
            target=self._generate_pdf_task,
            args=(project_id,)
        )
        thread.start()
        
        return {"status": "generating", "message": "PDF generation started"}
    
    def _generate_pdf_task(self, project_id: str):
        """Background task for PDF generation"""
        try:
            mongo = MongoService()
            s3 = S3Service()
            
            project = mongo.get_project(project_id)
            panels = project.get("panels", [])
            
            if not panels:
                mongo.update_project(project_id, {
                    "pdf_status": "error",
                    "pdf_error": "No panels found"
                })
                return
            
            # 🔒 VALIDATE: Check all panels are complete
            incomplete_panels = []
            for p in panels:
                if p.get("status") != "complete":
                    incomplete_panels.append(p.get("panel_id", "unknown"))
                elif not p.get("image_url"):
                    incomplete_panels.append(f"{p.get('panel_id', 'unknown')} (no image)")
            
            if incomplete_panels:
                error_msg = f"Cannot generate PDF: {len(incomplete_panels)} panel(s) not ready: {', '.join(incomplete_panels[:5])}"
                print(f"❌ PDF validation failed: {error_msg}")
                mongo.update_project(project_id, {
                    "pdf_status": "error",
                    "pdf_error": error_msg
                })
                return
            
            # Generate PDF (same logic as layout_and_stitch)
            pages: List[PageLayout] = []
            total_pages = math.ceil(len(panels) / 4)
            
            buf = BytesIO()
            c = canvas.Canvas(buf, pagesize=A4)
            width, height = A4
            
            # Tracking physical page numbers (including cover)
            current_physical_page = 1
            
            # Add cover page
            cover = project.get("cover")
            if cover and cover.get("image_url"):
                try:
                    # ✅ Robust: Added timeout and status check
                    resp = requests.get(cover["image_url"], timeout=30)
                    if resp.status_code == 200:
                        img_bytes = BytesIO(resp.content)
                        from reportlab.lib.utils import ImageReader
                        c.drawImage(ImageReader(img_bytes), 0, 0, width=width, height=height)
                        c.showPage()
                        current_physical_page += 1
                except Exception as e:
                    print(f"Error adding cover to PDF: {e}")
            
            # Add panel pages
            index = 0
            for _ in range(total_pages):
                subset = panels[index:index+4]
                index += 4
                
                cols, rows = 2, 2
                cell_w, cell_h = width / cols, height / rows
                page_panel_ids = []
                
                for i, p in enumerate(subset):
                    try:
                        row, col = i // cols, i % cols
                        x, y = col * cell_w, height - (row + 1) * cell_h
                        
                        # Fetch panel image with timeout
                        resp = requests.get(p["image_url"], timeout=30)
                        if resp.status_code != 200:
                            print(f"⚠️ Failed to fetch panel {p['panel_id']}: HTTP {resp.status_code}")
                            continue
                            
                        img_bytes = BytesIO(resp.content)
                        img = Image.open(img_bytes)
                        img.thumbnail((cell_w, cell_h))
                        temp = BytesIO()
                        img.save(temp, format="PNG")
                        temp.seek(0)
                        from reportlab.lib.utils import ImageReader
                        c.drawImage(ImageReader(temp), x, y, width=img.width, height=img.height)
                        
                        # Add dialogue box
                        script = project.get("script", [])
                        dialogue = ""
                        for sp in script:
                            if sp.get("panel_id") == p["panel_id"]:
                                dialogue = sp.get("dialogue", "")
                                break
                        
                        if dialogue:
                            import textwrap
                            d_lines = textwrap.wrap(dialogue, width=25)
                            line_height = 12
                            box_h = len(d_lines) * line_height + 10
                            box_w = 160
                            bx, by = x + 20, y + img.height - box_h - 20
                            
                            c.setFillColorRGB(1, 1, 1)
                            c.setStrokeColorRGB(0, 0, 0)
                            c.roundRect(bx, by, box_w, box_h, 5, fill=1, stroke=1)
                            
                            c.setFillColorRGB(0, 0, 0)
                            c.setFont("Helvetica", 10)
                            ty = by + box_h - 15
                            for line in d_lines:
                                c.drawString(bx + 5, ty, line)
                                ty -= line_height
                        
                        page_panel_ids.append(p["panel_id"])
                    
                    except Exception as e:
                        print(f"❌ Error adding panel {p.get('panel_id', 'unknown')} to PDF: {e}")
                        # Continue with next panel instead of failing entire PDF
                        continue

                
                c.showPage()
                pages.append(PageLayout(page_number=current_physical_page, panel_ids=page_panel_ids).__dict__)
                current_physical_page += 1
            
            c.save()
            buf.seek(0)
            
            # Upload PDF
            pdf_bytes = buf.getvalue()
            pdf_url = s3.upload_pdf(pdf_bytes, filename=f"comic_{project_id}")
            
            # Update project
            mongo.update_project(project_id, {
                "pages": pages,
                "status": "pdf_ready",
                "pdf_url": pdf_url,
                "pdf_status": "complete"
            })
            
            mongo.append_chat(project_id, {
                "role": "assistant",
                "content": "Comic book pages stitched into PDF.",
                "step": "pages",
                "attachments": [{"type": "pdf", "url": pdf_url}]
            })
            
            print(f"✅ PDF generation complete for project {project_id}")
            
        except Exception as e:
            print(f"❌ PDF generation failed: {e}")
            import traceback
            traceback.print_exc()
            try:
                mongo = MongoService()
                mongo.update_project(project_id, {
                    "pdf_status": "error",
                    "pdf_error": str(e)
                })
            except:
                pass
    
    def get_pdf_status(self, project_id: str) -> Dict[str, Any]:
        """Check PDF generation status"""
        project = self.mongo.get_project(project_id)
        
        return {
            "project_id": project_id,
            "status": project.get("pdf_status", "unknown"),
            "pdf_url": project.get("pdf_url"),
            "error": project.get("pdf_error"),
            "pages": project.get("pages", [])
        }
