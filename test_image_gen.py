import os
from dotenv import load_dotenv

load_dotenv()

try:
    from byteplussdkarkruntime import Ark
    
    client = Ark(
        api_key=os.getenv("BYTEPLUS_API_KEY"),
        base_url="https://ark.ap-southeast.bytepluses.com/api/v3"
    )
    
    model_image = os.getenv("BYTEPLUS_MODEL_IMAGE")
    print(f"Testing image generation with model: {model_image}")
    
    try:
        # Test image generation
        images_response = client.images.generate(
            model=model_image,
            prompt="A robot character, comic book style, full body",
            size="1024x1024",
            response_format="url",
            watermark=False
        )
        print(f"✅ Image generation successful!")
        print(f"Image URL: {images_response.data[0].url}")
        
    except Exception as e:
        print(f"❌ Error generating image:")
        print(f"   {str(e)}")
        print(f"\nTroubleshooting:")
        print(f"1. Check if model '{model_image}' supports image generation")
        print(f"2. Verify your API key has image generation permissions")
        print(f"3. Check if the model endpoint is correct in BytePlus console")
        
except Exception as e:
    print(f"Error: {e}")
