import os
from dotenv import load_dotenv

load_dotenv()

try:
    from byteplussdkarkruntime import Ark
    
    client = Ark(
        api_key=os.getenv("BYTEPLUS_API_KEY"),
        base_url="https://ark.ap-southeast.bytepluses.com/api/v3"
    )
    
    print("Testing BytePlus Ark connection...")
    print(f"API Key: {os.getenv('BYTEPLUS_API_KEY')[:20]}...")
    
    # Try to list available models or make a simple test call
    try:
        # Test with the model in .env
        model = os.getenv("BYTEPLUS_MODEL_SCRIPT")
        print(f"\nTesting model: {model}")
        
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "user", "content": "Say 'test successful'"}
            ]
        )
        print(f"✅ Success! Response: {completion.choices[0].message.content}")
        
    except Exception as e:
        print(f"❌ Error with model {model}:")
        print(f"   {str(e)}")
        print("\nPlease check:")
        print("1. Your API key has access to this model")
        print("2. The model endpoint name is correct")
        print("3. Try checking BytePlus Ark console for available models")
        
except ImportError:
    print("byteplussdkarkruntime not installed")
except Exception as e:
    print(f"Error: {e}")
