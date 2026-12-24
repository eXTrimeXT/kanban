import os
from typing import List, Optional
from fastapi import UploadFile, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from sqlalchemy.orm import selectinload
from ...project.models.Project import Project

from ..models.ProjectAttachment import ProjectAttachment
from ..schemas.project_attachment import ProjectAttachmentCreate, ProjectAttachmentUpdate, AttachmentResponse
from src.core.storage.local_storage import LocalFileStorage
from loguru import logger
from datetime import datetime, timezone
from pathlib import Path
from fastapi.responses import FileResponse

# Инициализируем хранилище (лучше вынести в конфиг или DI)
STORAGE_PATH = os.getenv("UPLOAD_DIR", "./uploads/projects") + "/projects"
file_storage = LocalFileStorage(STORAGE_PATH)


class AttachmentService:
    
    @staticmethod
    async def create_attachment(
        db: AsyncSession, 
        project_id: int, 
        file: UploadFile,
        upploader_id: Optional[str],
        description: Optional[str],
        metadata: Optional[dict] = None
    ) -> ProjectAttachment:
        """Загружает файл и создает запись в БД."""
        
        # 1. Проверяем существование проекта (чтобы не создавать "висячие" файлы)
        result = await db.execute(select(Project).where(Project.id == project_id))
        if not result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Project not found")

        # 2. Читаем контент и сохраняем файл
        content = await file.read()
        file_size = len(content)
        mime_type = file.content_type or "application/octet-stream"
        
        stored_path = file_storage.save(content, file.filename)
        stored_name = os.path.basename(stored_path)
        
        # 3. Создаем запись в БД (используем project_id напрямую)
        new_attachment = ProjectAttachment(
            project_id=project_id,
            original_name=file.filename,
            stored_name=stored_name,
            file_size=file_size,
            mime_type=mime_type,
            uploaded_by = upploader_id,
            description = description,
            file_metadata=metadata or {}
        )
        
        db.add(new_attachment)
        
        # 4. Явно обновляем время у родителя (вместо ненадежного листенера)
        await db.execute(
            update(Project)
            .where(Project.id == project_id)
            .values(update_at=datetime.now(timezone.utc))
        )
        
        await db.commit()
        await db.refresh(new_attachment)
        
        return new_attachment
    
    
    
    @staticmethod
    async def get_attachments_by_project(db: AsyncSession, project_id: int) -> List[ProjectAttachment]:
        """Получает список всех вложений проекта."""
        result = await db.execute(
            select(ProjectAttachment).where(ProjectAttachment.project_id == project_id)
        )
        return result.scalars().all()

    @staticmethod
    async def update_attachment_info(
        db: AsyncSession, 
        attachment_id: int, 
        update_data: ProjectAttachmentUpdate
    ) -> Optional[ProjectAttachment]:
        """Обновляет метаданные вложения."""
        
        # 1. Загружаем объект ВМЕСТЕ с проектом (чтобы сработал listener)
        result = await db.execute(
            select(ProjectAttachment)
            .options(selectinload(ProjectAttachment.project)) 
            .where(ProjectAttachment.id == attachment_id)
        )
        attachment = result.scalar_one_or_none()
        
        if not attachment:
            return None
            
        update_dict = update_data.model_dump(exclude_unset=True)
        if not update_dict:
            return attachment
            
        # 2. Меняем поля у объекта в памяти
        for key, value in update_dict.items():
            setattr(attachment, key, value)
            
        # 3. Коммитим
        # SQLAlchemy увидит изменения -> вызовет after_update -> 
        # listener найдет attachment.project и вызовет touch()
        await db.commit()
        
        # 4. Возвращаем актуальный объект
        await db.refresh(attachment)
        return attachment

    @staticmethod
    async def delete_attachment(db: AsyncSession, attachment_id: int) -> bool:
        """Удаляет вложение из БД и с диска."""
        # Находим запись, чтобы узнать путь и project_id
        result = await db.execute(select(ProjectAttachment).where(ProjectAttachment.id == attachment_id))
        attachment = result.scalar_one_or_none()
        
        if not attachment:
            return False
            
        project_id = attachment.project_id
        full_path = os.path.join(STORAGE_PATH, attachment.stored_name)
        
        # Удаляем файл
        try:
            file_storage.delete(full_path)
        except Exception as e:
            logger.error(f"Error deleting file {full_path}: {e}")
            
        # Удаляем из БД
        await db.execute(
            delete(ProjectAttachment).where(ProjectAttachment.id == attachment_id)
        )
        
        # Обновляем время у родителя
        await db.execute(
            update(Project)
            .where(Project.id == project_id)
            .values(update_at=datetime.now(timezone.utc))
        )
        
        await db.commit()
        return True
    
    @staticmethod
    async def get_attachment_by_id(
        db: AsyncSession, 
        attachment_id: int
    ) -> Optional[ProjectAttachment]:
        """
        Получает одно вложение по ID.
        Возвращает None, если вложение не найдено.
        """
        result = await db.execute(
            select(ProjectAttachment).where(ProjectAttachment.id == attachment_id)
        )
        return result.scalar_one_or_none()
    
    
    @staticmethod
    async def download_attachment(
        db: AsyncSession,
        project_id: int,
        attachment_id: int,
    ) -> FileResponse:
        """
        Скачивает файл вложения.
        
        Args:
            db: Сессия базы данных
            attachment_id: ID вложения
            project_id: ID проекта для проверки безопасности
            
        Returns:
            FileResponse с файлом для скачивания
            
        Raises:
            HTTPException: Если вложение не найдено или доступ запрещен
        """
        # Получаем вложение
        attachment = await AttachmentService.get_attachment_by_id(db, attachment_id)
        
        if not attachment:
            raise HTTPException(status_code=404, detail="Вложение не найдено")

        # Проверка безопасности: файл должен принадлежать запрашиваемому проекту
        if attachment.project_id != project_id:
            raise HTTPException(status_code=403, detail="Доступ запрещен")
        
        # Используем Path для безопасного формирования пути
        base_path = Path(STORAGE_PATH)
        file_path = base_path / attachment.stored_name
        
        # Защита от Path Traversal: убеждаемся, что путь находится внутри base_path
        try:
            file_path.resolve().relative_to(base_path.resolve())
        except ValueError:
            raise HTTPException(status_code=400, detail="Небезопасный путь к файлу")

        if not file_path.exists():
            logger.error(f"Файл отсутствует на диске: {file_path}")
            raise HTTPException(status_code=500, detail="Файл поврежден или удален")
        
        # Обновляем last_activity_at у проекта при скачивании
        await db.execute(
            update(Project)
            .where(Project.id == project_id)
            .values(last_activity_at=datetime.now(timezone.utc))
        )
        await db.commit()
        
        return FileResponse(
            path=str(file_path),
            filename=attachment.original_name,
            media_type=attachment.mime_type
        )