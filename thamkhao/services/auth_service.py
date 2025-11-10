"""
Auth Service - Authentication and authorization (Optional for MVP)

Handles:
- JWT token generation and validation
- OAuth2 integration (Google, Zalo)
- User session management
- Role-based access control
"""

from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
from config.settings import AUTH_CONFIG

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class AuthService:
    """Service for authentication and authorization"""
    
    def __init__(self):
        """Initialize auth service"""
        self.secret_key = AUTH_CONFIG.get("secret_key", "your-secret-key")
        self.algorithm = AUTH_CONFIG.get("algorithm", "HS256")
        self.access_token_expire_minutes = AUTH_CONFIG.get("access_token_expire_minutes", 30)
    
    def create_access_token(
        self,
        data: Dict[str, Any],
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """
        Create JWT access token
        
        Args:
            data: Data to encode in token
            expires_delta: Optional expiration time
            
        Returns:
            JWT token string
        """
        try:
            to_encode = data.copy()
            
            if expires_delta:
                expire = datetime.utcnow() + expires_delta
            else:
                expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
            
            to_encode.update({"exp": expire})
            
            encoded_jwt = jwt.encode(
                to_encode,
                self.secret_key,
                algorithm=self.algorithm
            )
            
            return encoded_jwt
            
        except Exception as e:
            print(f"❌ Error creating access token: {e}")
            raise
    
    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Verify and decode JWT token
        
        Args:
            token: JWT token to verify
            
        Returns:
            Decoded token data or None if invalid
        """
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm]
            )
            return payload
            
        except JWTError as e:
            print(f"❌ Invalid token: {e}")
            return None
    
    def hash_password(self, password: str) -> str:
        """
        Hash password using bcrypt
        
        Args:
            password: Plain text password
            
        Returns:
            Hashed password
        """
        return pwd_context.hash(password)
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """
        Verify password against hash
        
        Args:
            plain_password: Plain text password
            hashed_password: Hashed password to compare
            
        Returns:
            True if passwords match
        """
        return pwd_context.verify(plain_password, hashed_password)
    
    async def authenticate_user(
        self,
        username: str,
        password: str
    ) -> Optional[Dict[str, Any]]:
        """
        Authenticate user with username/password
        
        Args:
            username: Username
            password: Password
            
        Returns:
            User data if authenticated, None otherwise
        """
        # TODO: Implement user authentication
        # - Get user from database
        # - Verify password
        # - Return user data
        
        return None
    
    def create_oauth_token(
        self,
        provider: str,
        provider_token: str
    ) -> Optional[str]:
        """
        Create token from OAuth provider
        
        Args:
            provider: OAuth provider (google, zalo, etc.)
            provider_token: Token from provider
            
        Returns:
            JWT token or None
        """
        # TODO: Implement OAuth token exchange
        # - Verify provider token
        # - Get or create user
        # - Generate JWT token
        
        return None
    
    def check_permission(
        self,
        user_role: str,
        required_role: str
    ) -> bool:
        """
        Check if user has required permission
        
        Args:
            user_role: User's role
            required_role: Required role for action
            
        Returns:
            True if authorized
        """
        # TODO: Implement role hierarchy
        role_hierarchy = {
            "admin": 3,
            "agent": 2,
            "user": 1
        }
        
        user_level = role_hierarchy.get(user_role, 0)
        required_level = role_hierarchy.get(required_role, 0)
        
        return user_level >= required_level

