from aiogram.fsm.state import State, StatesGroup


class AddRecordState(StatesGroup):
    full_name = State()
    phone = State()
    note = State()
    confirm = State()


class SearchRecordState(StatesGroup):
    query = State()


class DeleteRecordState(StatesGroup):
    record_id = State()
