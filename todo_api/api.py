from ninja import NinjaAPI
from users.api import router as users_router
from todos.api import router as todos_router

api = NinjaAPI(title="Todo API")

api.add_router("/users/", users_router)
api.add_router("/todos/", todos_router)