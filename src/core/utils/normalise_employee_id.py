# src\core\utils\normalise_employee_id.py
# from src.core.utils.normalise_employee_id import normalise_employee_id

def normalise_employee_id(employee_id: str, mode: str = '0') -> str | None:
    """
    Универсальная нормализация employee_id.

    Args:
        employee_id (str): Исходный идентификатор.
        mode (str, optional): Формат результата.
            - '00' (или '0')  → паддинг нулями до 10 символов: '0000000123'
            - 'gw'            → формат 'gw07' + последние 6 символов: 'gw07123456'
            Defaults to '0'.

    Returns:
        str: Нормализованный идентификатор.

    Raises:
        ValueError: Если передан неподдерживаемый mode.

    Examples:
        >>> normalise_employee_id('123', mode='00')
        '0000000123'
        >>> normalise_employee_id('123456', mode='gw')
        'gw07123456'
    """
    if not isinstance(employee_id, str):
        # raise TypeError(f"Ожидается str, получено {type(employee_id).__name__}")
        return None

    if mode in ('0', '00'):
        return '0' * (10 - len(employee_id[-6:])) + employee_id[-6:]

    if mode == 'gw':
        padded = '000000000' + employee_id
        return 'gw07' + padded[-6:]

    raise ValueError(f"Неподдерживаемый mode: {mode!r}. Допустимо: '0'/'00', 'gw'")