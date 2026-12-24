# src\app\apps\kanban2\modules\task\task_boards\schemas\permissions.py
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Literal


# ============ Вспомогательные алиасы ============
# Уровень доступа к операциям с задачами/подзадачами
AccessLevel = Literal["all", "assigned", "none"]
SubtaskCreateLevel = Literal["all", "my", "assigned_to_task", "none"]
SubtaskOrderLevel = Literal["all", "assigned_to_task", "none"]


# ============ 1. Проект ============
class ProjectPermissions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    delete_project: bool = Field(False, description="Удаление текущего проекта")
    edit_project: bool = Field(False, description="Редактирование данных проекта")
    edit_managers: bool = Field(False, description="Редактирование руководящих пользователей проекта")
    upload_attachments: bool = Field(False, description="Загрузка вложений")
    change_users: bool = Field(False, description="Изменение списка пользователей")
    edit_user_permissions: bool = Field(False, description="Редактирование прав пользователя")
    archive_project: bool = Field(False, description="Архивирование проекта")
    export_project: bool = Field(False, description="Экспорт данных проекта")
    delete_attachments: bool = Field(False, description="Удаление вложений")
    view_audit_log: bool = Field(False, description="Просмотр журнала аудита")


# ============ 2. Доска ============
class BoardPermissions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    edit_settings: bool = Field(False, description="Изменение настроек доски")
    view_task_tree: bool = Field(False, description="Получение дерева задач/подзадач")
    configure_automation: bool = Field(False, description="Настройка автоматизации")
    create_board: bool = Field(False, description="Создание доски")
    delete_board: bool = Field(False, description="Удаление доски")
    export_board: bool = Field(False, description="Экспорт доски")


# ============ 3. Колонки ============
class ColumnPermissions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manage_columns: bool = Field(False, description="Управление колонками")
    create_columns: bool = Field(False, description="Создание колонок")
    delete_columns: bool = Field(False, description="Удаление колонок")
    reorder_columns: bool = Field(False, description="Изменение порядка колонок")
    archive_columns: bool = Field(False, description="Архивирование колонок")


# ============ 4. Задачи ============
class TaskPermissions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    create_task: bool = Field(False, description="Создание задачи")
    edit_tasks: AccessLevel = Field("none", description="Редактирование задач")
    delete_tasks: AccessLevel = Field("none", description="Удаление задач")
    view_tasks: AccessLevel = Field("none", description="Просмотр задач")
    change_status: AccessLevel = Field("none", description="Изменение статуса")
    reorder_tasks: bool = Field(False, description="Изменение порядка задач")
    move_tasks: AccessLevel = Field("none", description="Движение задач между колонками")
    manage_attachments: bool = Field(False, description="Управление вложениями в задачах")


# ============ 5. Подзадачи ============
class SubtaskPermissions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    create_subtasks: SubtaskCreateLevel = Field(
        "none", description="Создание подзадач"
    )
    edit_subtasks: AccessLevel = Field("none", description="Редактирование подзадач")
    delete_subtasks: AccessLevel = Field("none", description="Удаление подзадач")
    view_subtasks: AccessLevel = Field("none", description="Просмотр подзадач")
    change_status: AccessLevel = Field("none", description="Изменение статуса подзадач")
    reorder_subtasks: SubtaskOrderLevel = Field(
        "none", description="Изменение порядка подзадач"
    )


# ============ Корневая схема ============
class PermissionSchema(BaseModel):
    """Схема для валидации прав доступа по проектам и задачам в нём"""

    model_config = ConfigDict(extra="forbid")

    project: ProjectPermissions = Field(default_factory=ProjectPermissions)
    board: BoardPermissions = Field(default_factory=BoardPermissions)
    columns: ColumnPermissions = Field(default_factory=ColumnPermissions)
    tasks: TaskPermissions = Field(default_factory=TaskPermissions)
    subtasks: SubtaskPermissions = Field(default_factory=SubtaskPermissions)

"""
    1. Проект
        1) Удаление текущего проекта (Да, нет)
        2) Редактирование данных проекта (да, нет)
        3) Редактирование рукофодящих пользователей проекта (да, нет)
        4) Загрузка вложений (да, нет)
        5) Изменение списка пользователей (да, нет)
        6) Редактирование прав пользователя (да, нет)
        7) Архивирование проекта (да, нет)
        8) Экспорт данных проекта (да, нет)
        9) Удаление вложений (да, нет)
        10) Просмотр журнала аудита (да, нет)
        
    2. Доска
        1) Изменение настроек доски 
        2) Получение дерева задач подзадач
        3) Настройка автоматизации
        4) Создание доски
        5) Удаление доски
        6) Экспорт доски
        
    3. Колонки
        1) управление колонками
        2) создание колонок
        3) удаление колонок
        4) изменение порядка колонок
        5) Архивирование колонок
    4. Задачи
        1) создание задачи
        2) редактирование задач (все, назначенные, никакие)
        3) удление (все, назначенные, никакие)
        4) просмотр задач (все, назначенные, никакие)
        5) Изменение статуса (все, назначенные, никакие)
        6) Изменение порядка задач
        7) Движение задач между колонками (все, назначенные, никакие)
        8) Управление вложениями в задачах
    5. Подзадачи
        1) создание подзадач (все, мои задачи, назначенные на задачу, нет)
        2) редактирование задач (все, назначенные, никакие)
        3) удление (все, назначенные, никакие)
        4) просмотр подзадач (все, назначенные, никакие)
        5) Изменение статуса (все, назначенные, никакие)
        6) Изменение порядка под-задач (все, назначенные на задачу, нет)
"""