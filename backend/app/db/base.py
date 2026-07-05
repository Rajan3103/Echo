from sqlalchemy.orm import declarative_base

Base = declarative_base()

# Import all models here for Alembic autogenerate support
from app.models.user import User, user_role
from app.models.role import Role
from app.models.session import Session
from app.models.chat import Folder, Conversation, Message, Attachment
from app.models.memory import Memory
from app.models.tool import ToolPermission
