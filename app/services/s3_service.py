"""Cloudflare R2 storage service - S3-compatible object storage."""
import logging
import os
import uuid
from datetime import datetime
from io import BytesIO
from typing import Optional, Tuple

from PIL import Image

from app.config import Config

logger = logging.getLogger("comic_flow.s3")


class S3Service:
    """Cloudflare R2 storage - S3-compatible object storage."""

    def __init__(self) -> None:
        """Initialize the S3 service with R2 or local fallback."""
        self.bucket = Config.R2_BUCKET
        self.endpoint = Config.R2_ENDPOINT
        self.public_url = getattr(Config, 'R2_PUBLIC_URL', None)
        self.client = None
        self.local_dir: Optional[str] = None

        self._initialize_client()

    def _initialize_client(self) -> None:
        """Initialize boto3 client for R2 (S3-compatible)."""
        try:
            import boto3
            self.client = boto3.client(
                's3',
                endpoint_url=self.endpoint,
                aws_access_key_id=Config.R2_ACCESS_KEY,
                aws_secret_access_key=Config.R2_SECRET_KEY,
                region_name='auto'
            )
            logger.info("Using R2 Storage: %s", self.bucket)
        except Exception as err:
            logger.warning("R2 connection failed, falling back to LOCAL storage: %s", err)
            self.client = None
            self.local_dir = os.path.join(os.getcwd(), "app", "static", "uploads")
            os.makedirs(self.local_dir, exist_ok=True)
            logger.info("Using LOCAL storage: %s", self.local_dir)

    def _generate_path(self, category: str, filename: str) -> str:
        """Helper to generate descriptive storage path."""
        now = datetime.now()
        date_folder = now.strftime("%Y-%m-%d")
        time_prefix = now.strftime("%H%M%S")

        # Clean filename: remove spaces, ensure extension
        clean_name = filename.replace(" ", "_")
        if not any(clean_name.endswith(ext) for ext in ['.png', '.jpg', '.pdf']):
            clean_name += ".png"

        return f"uploads/{date_folder}/{category}/{time_prefix}_{clean_name}"

    def upload_image_bytes(
        self, data: bytes, category: str = "output", filename: Optional[str] = None
    ) -> Tuple[str, str]:
        """Upload images to R2 and return public URLs with descriptive naming."""
        if not filename:
            filename = f"image_{uuid.uuid4().hex[:8]}"

        if not self.client:
            return self._upload_local(data, category, filename)

        try:
            original_key = self._generate_path(category, filename)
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
            image_url, thumb_url = self._get_public_urls(original_key, thumb_key)
            logger.info("R2 upload successful: %s", original_key)
            return image_url, thumb_url

        except Exception as err:
            logger.error("R2 upload error: %s", err)
            return (
                f"https://{self.bucket}/error.png",
                f"https://{self.bucket}/error_thumb.png"
            )

    def _get_public_urls(self, original_key: str, thumb_key: str) -> Tuple[str, str]:
        """Get public URLs for uploaded files."""
        if self.public_url and self.public_url != "https://pub-xxx.r2.dev":
            return (
                f"{self.public_url}/{original_key}",
                f"{self.public_url}/{thumb_key}"
            )

        # Generate pre-signed URLs (valid for 7 days)
        return (
            self.client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket, 'Key': original_key},
                ExpiresIn=604800
            ),
            self.client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket, 'Key': thumb_key},
                ExpiresIn=604800
            )
        )

    def upload_pdf(self, data: bytes, filename: str = "comic.pdf") -> str:
        """Upload PDF to R2 with descriptive naming."""
        if not self.client:
            return self._upload_pdf_local(data, filename)

        try:
            pdf_filename = filename if filename.endswith('.pdf') else f"{filename}.pdf"
            pdf_key = self._generate_path("output", pdf_filename)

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
                    'get_object',
                    Params={'Bucket': self.bucket, 'Key': pdf_key},
                    ExpiresIn=604800
                )

            logger.info("R2 PDF upload successful: %s", pdf_key)
            return pdf_url

        except Exception as err:
            logger.error("R2 PDF upload error: %s", err)
            return f"https://{self.bucket}/error.pdf"

    def _upload_local(
        self, data: bytes, category: str, filename: str
    ) -> Tuple[str, str]:
        """Fallback local storage with naming convention."""
        try:
            now = datetime.now()
            date_folder = now.strftime("%Y-%m-%d")
            time_prefix = now.strftime("%H%M%S")
            clean_name = f"{time_prefix}_{filename.replace(' ', '_')}"
            if not clean_name.endswith('.png'):
                clean_name += ".png"

            save_dir = os.path.join(self.local_dir, date_folder, category)
            os.makedirs(save_dir, exist_ok=True)

            filepath = os.path.join(save_dir, clean_name)
            with open(filepath, 'wb') as file:
                file.write(data)

            # Thumbnail
            thumb_dir = os.path.join(self.local_dir, date_folder, "thumbnails")
            os.makedirs(thumb_dir, exist_ok=True)
            thumb_name = clean_name.replace(".png", "_thumb.png")
            thumb_path = os.path.join(thumb_dir, thumb_name)

            img = Image.open(BytesIO(data))
            img.thumbnail((256, 256))
            img.save(thumb_path, format="PNG")

            base_url = "http://localhost:5000/static/uploads"
            image_url = f"{base_url}/{date_folder}/{category}/{clean_name}"
            thumb_url = f"{base_url}/{date_folder}/thumbnails/{thumb_name}"
            return image_url, thumb_url

        except Exception as err:
            logger.error("Local save error: %s", err)
            return (
                "http://localhost:5000/error.png",
                "http://localhost:5000/error_thumb.png"
            )

    def _upload_pdf_local(self, data: bytes, filename: str) -> str:
        """Fallback local PDF storage."""
        try:
            now = datetime.now()
            date_folder = now.strftime("%Y-%m-%d")
            time_prefix = now.strftime("%H%M%S")
            clean_name = f"{time_prefix}_{filename.replace(' ', '_')}"
            if not clean_name.endswith('.pdf'):
                clean_name += ".pdf"

            save_dir = os.path.join(self.local_dir, date_folder, "output")
            os.makedirs(save_dir, exist_ok=True)

            filepath = os.path.join(save_dir, clean_name)
            with open(filepath, 'wb') as file:
                file.write(data)

            return f"http://localhost:5000/static/uploads/{date_folder}/output/{clean_name}"

        except Exception as err:
            logger.error("Local PDF save error: %s", err)
            return "http://localhost:5000/error.pdf"

    def get_object_bytes(self, key: str) -> Optional[bytes]:
        """Fetch raw bytes for an object directly from R2/Local storage."""
        if not self.client:
            return self._get_local_bytes(key)

        try:
            response = self.client.get_object(Bucket=self.bucket, Key=key)
            return response['Body'].read()
        except Exception as err:
            logger.error("Error fetching object from R2 (%s): %s", key, err)
            return None

    def _get_local_bytes(self, path: str) -> Optional[bytes]:
        """Fetch raw bytes from local storage."""
        try:
            # Handle both full URLs and keys
            if "uploads/" in path:
                relative_path = path.split("uploads/")[1]
                full_path = os.path.join(self.local_dir, relative_path)
            else:
                full_path = os.path.join(self.local_dir, path)

            if os.path.exists(full_path):
                with open(full_path, 'rb') as f:
                    return f.read()
            return None
        except Exception as err:
            logger.error("Error reading local file (%s): %s", path, err)
            return None
