# Import every SQLAlchemy model so relationships resolve and Alembic sees all tables
from app.models.user import User, user_role
from app.models.role import Role
from app.models.session import Session
from app.models.chat import Attachment, Conversation, Folder, Message
from app.models.memory import Memory
from app.models.tool import ToolPermission
