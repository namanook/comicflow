import os
import uuid
from io import BytesIO
from datetime import datetime
from PIL import Image
from app.config import Config

class S3Service:
    """Cloudflare R2 storage - S3-compatible object storage"""
    def __init__(self):
        self.bucket = Config.R2_BUCKET
        self.endpoint = Config.R2_ENDPOINT
        self.public_url = getattr(Config, 'R2_PUBLIC_URL', None)
        
        # Initialize boto3 client for R2 (S3-compatible)
        try:
            import boto3
            self.client = boto3.client(
                's3',
                endpoint_url=self.endpoint,
                aws_access_key_id=Config.R2_ACCESS_KEY,
                aws_secret_access_key=Config.R2_SECRET_KEY,
                region_name='auto'  # R2 uses 'auto'
            )
            print(f"✅ Using R2 Storage: {self.bucket}")
        except Exception as e:
            print(f"⚠️  R2 connection failed, falling back to LOCAL storage: {e}")
            self.client = None
            self.local_dir = os.path.join(os.getcwd(), "app", "static", "uploads")
            os.makedirs(self.local_dir, exist_ok=True)
            print(f"Using LOCAL storage: {self.local_dir}")

    def _generate_path(self, category: str, filename: str) -> str:
        """Helper to generate descriptive storage path: uploads/YYYY-MM-DD/category/HHMMSS_filename"""
        now = datetime.now()
        date_folder = now.strftime("%Y-%m-%d")
        time_prefix = now.strftime("%H%M%S")
        
        # Clean filename: remove spaces, ensure extension
        clean_name = filename.replace(" ", "_")
        if not (clean_name.endswith('.png') or clean_name.endswith('.jpg') or clean_name.endswith('.pdf')):
            clean_name += ".png"
            
        return f"uploads/{date_folder}/{category}/{time_prefix}_{clean_name}"

    def upload_image_bytes(self, data: bytes, category: str = "output", filename: str = None) -> (str, str):
        """Upload images to R2 and return public URLs with descriptive naming"""
        
        # Generate filename if not provided
        if not filename:
            filename = f"image_{uuid.uuid4().hex[:8]}"
            
        # Fallback to local if R2 not available
        if not self.client:
            return self._upload_local(data, category, filename)
        
        try:
            # Generate paths
            original_key = self._generate_path(category, filename)
            
            # Thumbnail naming convention
            thumb_name = filename.split('.')[0] + "_thumb.png"
            thumb_key = self._generate_path("thumbnails", thumb_name)
            
            # Upload original image
            self.client.put_object(
                Bucket=self.bucket,
                Key=original_key,
                Body=data,
                ContentType='image/png',
                ACL='public-read'
            )
            
            # Create and upload thumbnail
            img = Image.open(BytesIO(data))
            img.thumbnail((256, 256))
            thumb_buffer = BytesIO()
            img.save(thumb_buffer, format='PNG')
            thumb_buffer.seek(0)
            
            self.client.put_object(
                Bucket=self.bucket,
                Key=thumb_key,
                Body=thumb_buffer.getvalue(),
                ContentType='image/png',
                ACL='public-read'
            )
            
            # Construct public URLs
            if self.public_url and self.public_url != "https://pub-xxx.r2.dev":
                image_url = f"{self.public_url}/{original_key}"
                thumb_url = f"{self.public_url}/{thumb_key}"
            else:
                # Generate pre-signed URLs (valid for 7 days)
                image_url = self.client.generate_presigned_url(
                    'get_object', Params={'Bucket': self.bucket, 'Key': original_key}, ExpiresIn=604800
                )
                thumb_url = self.client.generate_presigned_url(
                    'get_object', Params={'Bucket': self.bucket, 'Key': thumb_key}, ExpiresIn=604800
                )
            
            print(f"✅ R2 upload: {original_key}")
            return image_url, thumb_url
            
        except Exception as e:
            print(f"❌ R2 upload error: {e}")
            return (f"https://{self.bucket}/error.png", f"https://{self.bucket}/error_thumb.png")

    def upload_pdf(self, data: bytes, filename: str = "comic.pdf") -> str:
        """Upload PDF to R2 with descriptive naming"""
        
        if not self.client:
            return self._upload_pdf_local(data, filename)
        
        try:
            pdf_key = self._generate_path("output", filename if filename.endswith('.pdf') else filename + ".pdf")
            
            self.client.put_object(
                Bucket=self.bucket,
                Key=pdf_key,
                Body=data,
                ContentType='application/pdf',
                ACL='public-read'
            )
            
            if self.public_url and self.public_url != "https://pub-xxx.r2.dev":
                pdf_url = f"{self.public_url}/{pdf_key}"
            else:
                pdf_url = self.client.generate_presigned_url(
                    'get_object', Params={'Bucket': self.bucket, 'Key': pdf_key}, ExpiresIn=604800
                )
            
            print(f"✅ R2 PDF upload: {pdf_key}")
            return pdf_url
            
        except Exception as e:
            print(f"❌ R2 PDF upload error: {e}")
            return f"https://{self.bucket}/error.pdf"

    def _upload_local(self, data: bytes, category: str, filename: str) -> (str, str):
        """Fallback local storage with naming convention"""
        try:
            now = datetime.now()
            date_folder = now.strftime("%Y-%m-%d")
            time_prefix = now.strftime("%H%M%S")
            clean_name = f"{time_prefix}_{filename.replace(' ', '_')}"
            if not clean_name.endswith('.png'): clean_name += ".png"
            
            save_dir = os.path.join(self.local_dir, date_folder, category)
            os.makedirs(save_dir, exist_ok=True)
            
            filepath = os.path.join(save_dir, clean_name)
            with open(filepath, 'wb') as f:
                f.write(data)
                
            # Thumbnail
            thumb_dir = os.path.join(self.local_dir, date_folder, "thumbnails")
            os.makedirs(thumb_dir, exist_ok=True)
            thumb_name = clean_name.replace(".png", "_thumb.png")
            thumb_path = os.path.join(thumb_dir, thumb_name)
            
            img = Image.open(BytesIO(data))
            img.thumbnail((256, 256))
            img.save(thumb_path, format="PNG")
            
            image_url = f"http://localhost:5000/static/uploads/{date_folder}/{category}/{clean_name}"
            thumb_url = f"http://localhost:5000/static/uploads/{date_folder}/thumbnails/{thumb_name}"
            return image_url, thumb_url
        except Exception as e:
            print(f"Local save error: {e}")
            return ("http://localhost:5000/error.png", "http://localhost:5000/error_thumb.png")

    def _upload_pdf_local(self, data: bytes, filename: str) -> str:
        """Fallback local PDF storage"""
        try:
            now = datetime.now()
            date_folder = now.strftime("%Y-%m-%d")
            time_prefix = now.strftime("%H%M%S")
            clean_name = f"{time_prefix}_{filename.replace(' ', '_')}"
            if not clean_name.endswith('.pdf'): clean_name += ".pdf"
            
            save_dir = os.path.join(self.local_dir, date_folder, "output")
            os.makedirs(save_dir, exist_ok=True)
            
            filepath = os.path.join(save_dir, clean_name)
            with open(filepath, 'wb') as f:
                f.write(data)
            
            return f"http://localhost:5000/static/uploads/{date_folder}/output/{clean_name}"
        except Exception as e:
            print(f"Local PDF save error: {e}")
            return "http://localhost:5000/error.pdf"
