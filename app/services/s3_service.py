import os
import uuid
from io import BytesIO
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

    def upload_image_bytes(self, data: bytes, key_prefix: str) -> (str, str):
        """Upload images to R2 and return public URLs"""
        
        # Fallback to local if R2 not available
        if not self.client:
            return self._upload_local(data, key_prefix)
        
        try:
            image_id = uuid.uuid4().hex
            
            # Organize in comic-flow folder with proper structure
            # key_prefix examples: "characters/693a...", "panels/693a..."
            original_key = f"comic-flow/{key_prefix}/{image_id}.png"
            thumb_key = f"comic-flow/{key_prefix}/thumb_{image_id}.png"
            
            # Upload original image
            self.client.put_object(
                Bucket=self.bucket,
                Key=original_key,
                Body=data,
                ContentType='image/png'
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
                ContentType='image/png'
            )
            
            # Construct public URLs
            if self.public_url and self.public_url != "https://pub-xxx.r2.dev":
                # Use custom public URL if set
                image_url = f"{self.public_url}/{original_key}"
                thumb_url = f"{self.public_url}/{thumb_key}"
            else:
                # Generate pre-signed URLs (valid for 7 days)
                image_url = self.client.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': self.bucket, 'Key': original_key},
                    ExpiresIn=604800  # 7 days
                )
                thumb_url = self.client.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': self.bucket, 'Key': thumb_key},
                    ExpiresIn=604800
                )
            
            print(f"✅ R2 upload: {original_key}")
            return image_url, thumb_url
            
        except Exception as e:
            print(f"❌ R2 upload error: {e}")
            import traceback
            traceback.print_exc()
            # Fallback to mock URLs
            return (
                f"https://{self.bucket}/error.png",
                f"https://{self.bucket}/error_thumb.png"
            )
    
    def _upload_local(self, data: bytes, key_prefix: str) -> (str, str):
        """Fallback local storage"""
        try:
            image_id = uuid.uuid4().hex
            filename = f"{image_id}.png"
            thumb_filename = f"thumb_{image_id}.png"
            
            # Create subdirectory
            subdir_name = key_prefix.replace("/", "_")
            subdir = os.path.join(self.local_dir, subdir_name)
            os.makedirs(subdir, exist_ok=True)
            
            # Save original
            filepath = os.path.join(subdir, filename)
            with open(filepath, 'wb') as f:
                f.write(data)
            
            # Save thumbnail
            img = Image.open(BytesIO(data))
            img.thumbnail((256, 256))
            thumb_path = os.path.join(subdir, thumb_filename)
            img.save(thumb_path, format="PNG")
            
            # Return localhost URLs
            image_url = f"http://localhost:5000/static/uploads/{subdir_name}/{filename}"
            thumb_url = f"http://localhost:5000/static/uploads/{subdir_name}/{thumb_filename}"
            
            print(f"Local save: {image_url}")
            return image_url, thumb_url
            
        except Exception as e:
            print(f"Local save error: {e}")
            return ("http://localhost:5000/error.png", "http://localhost:5000/error_thumb.png")
    
    def upload_pdf(self, data: bytes, key_prefix: str, filename: str = "comic.pdf") -> str:
        """Upload PDF to R2 (no thumbnail needed)"""
        
        # Fallback to local if R2 not available
        if not self.client:
            return self._upload_pdf_local(data, key_prefix, filename)
        
        try:
            # Upload to comic-flow/pdfs/{project_id}/comic.pdf
            pdf_key = f"comic-flow/pdfs/{key_prefix}/{filename}"
            
            self.client.put_object(
                Bucket=self.bucket,
                Key=pdf_key,
                Body=data,
                ContentType='application/pdf'
            )
            
            # Construct public URL
            if self.public_url and self.public_url != "https://pub-xxx.r2.dev":
                pdf_url = f"{self.public_url}/{pdf_key}"
            else:
                # Generate pre-signed URL (valid for 7 days)
                pdf_url = self.client.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': self.bucket, 'Key': pdf_key},
                    ExpiresIn=604800
                )
            
            print(f"✅ R2 PDF upload: {pdf_key}")
            return pdf_url
            
        except Exception as e:
            print(f"❌ R2 PDF upload error: {e}")
            return f"https://{self.bucket}/error.pdf"
    
    def _upload_pdf_local(self, data: bytes, key_prefix: str, filename: str) -> str:
        """Fallback local PDF storage"""
        try:
            subdir_name = key_prefix.replace("/", "_")
            subdir = os.path.join(self.local_dir, "pdfs", subdir_name)
            os.makedirs(subdir, exist_ok=True)
            
            filepath = os.path.join(subdir, filename)
            with open(filepath, 'wb') as f:
                f.write(data)
            
            pdf_url = f"http://localhost:5000/static/uploads/pdfs/{subdir_name}/{filename}"
            print(f"Local PDF save: {pdf_url}")
            return pdf_url
            
        except Exception as e:
            print(f"Local PDF save error: {e}")
            return "http://localhost:5000/error.pdf"
