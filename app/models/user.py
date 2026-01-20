"""User model with JWT verification for stateless auth."""
import os
import logging
import jwt

logger = logging.getLogger("comic_flow.user")


class User:
    """User helper class for JWT operations (stateless auth)."""
    
    @staticmethod
    def get_jwt_secret() -> str:
        """Get JWT secret from environment."""
        secret = os.getenv('JWT_SECRET')
        if not secret:
            raise ValueError("JWT_SECRET environment variable not set")
        return secret
    
    @staticmethod
    def get_jwt_algorithm() -> str:
        """Get JWT algorithm from environment."""
        return os.getenv('JWT_ALGORITHM', 'HS256')
    
    @staticmethod
    def verify_token(token: str) -> dict:
        """
        Verify JWT token and return decoded payload.
        
        Args:
            token: JWT token string
            
        Returns:
            Decoded JWT payload as dictionary
            
        Raises:
            jwt.ExpiredSignatureError: If token is expired
            jwt.InvalidTokenError: If token is invalid
            ValueError: If JWT_SECRET is not configured
        """
        return jwt.decode(
            token,
            User.get_jwt_secret(),
            algorithms=[User.get_jwt_algorithm()]
        )
