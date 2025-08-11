from ninja import Router, File, UploadedFile
from ninja.pagination import paginate  
from ninja.errors import HttpError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.shortcuts import get_object_or_404
from django.core.paginator import Paginator

from .models import Todo
from .schema import TodoIn, TodoOut, PaginatedTodos
from users.auth import JWTAuth

# Download attachment
from django.http import FileResponse
import os

router = Router()

# Helper: permission check
def _assert_owner_or_admin(request_user, todo: Todo):
    if request_user.is_staff:
        return
    if todo.user_id != request_user.id:
        raise HttpError(403, "Forbidden")

# Create a todo
@router.post("/", response=TodoOut, auth=JWTAuth())
def create_todo(request, payload: TodoIn):
    todo = Todo.objects.create(user=request.auth, **payload.dict())
    return todo

# Retrieve a single todo
@router.get("/{todo_id}", response=TodoOut, auth=JWTAuth())
def get_todo(request, todo_id: int):
    todo = get_object_or_404(Todo, id=todo_id)
    _assert_owner_or_admin(request.auth, todo)
    return todo

# Update a todo (full replacement)
@router.put("/{todo_id}", response=TodoOut, auth=JWTAuth())
def update_todo(request, todo_id: int, payload: TodoIn):
    todo = get_object_or_404(Todo, id=todo_id)
    _assert_owner_or_admin(request.auth, todo)
    for attr, val in payload.dict().items():
        setattr(todo, attr, val)
    todo.save()
    return todo

# Partial update (PATCH-like)
@router.patch("/{todo_id}", response=TodoOut, auth=JWTAuth())
def patch_todo(request, todo_id: int, payload: TodoIn):
    todo = get_object_or_404(Todo, id=todo_id)

    _assert_owner_or_admin(request.auth, todo)
    
    for k, v in payload.dict(exclude_unset=True).items():
        setattr(todo, k, v)
    todo.save()
    return todo

# Delete
@router.delete("/{todo_id}", auth=JWTAuth())
def delete_todo(request, todo_id: int):
    todo = get_object_or_404(Todo, id=todo_id)
    _assert_owner_or_admin(request.auth, todo)
    todo.delete()
    return {"success": True}

# List with pagination + filters
@router.get("/", response=PaginatedTodos, auth=JWTAuth())
def list_todos(request, page: int = 1, per_page: int = 20, completed: bool | None = None, search: str | None = None):
    qs = Todo.objects.all()
    # normal users only see own todos
    if not request.auth.is_staff:
        qs = qs.filter(user=request.auth)

    if completed is not None:
        qs = qs.filter(completed=completed)
    if search:
        qs = qs.filter(title__icontains=search)

    qs = qs.order_by("-created_at")
    paginator = Paginator(qs, per_page)
    page_obj = paginator.get_page(page)
    items = list(page_obj.object_list)

    meta = {
        "page": page_obj.number,
        "per_page": per_page,
        "total_pages": paginator.num_pages,
        "total_items": paginator.count,
        "has_next": page_obj.has_next(),
        "has_prev": page_obj.has_previous()
    }
    return {"items": items, "meta": meta}



# Upload attachment
@router.post("/{todo_id}/upload", response=TodoOut, auth=JWTAuth())
def upload_attachment(request, todo_id: int, file: UploadedFile = File(...)):
    todo = get_object_or_404(Todo, id=todo_id)
    _assert_owner_or_admin(request.auth, todo)

    # Basic validation
    file.file.seek(0, 2)
    size = file.file.tell()
    file.file.seek(0)
    MAX_BYTES = 10 * 1024 * 1024  # 10 MB
    if size > MAX_BYTES:
        raise HttpError(400, "File too large (max 10MB)")

    # Save file
    save_path = f"attachments/todo_{todo_id}/{file.filename}"
    content = file.file.read()
    saved_path = default_storage.save(save_path, ContentFile(content))

    todo.attachment.name = saved_path
    todo.save()
    return todo


@router.get("/{todo_id}/download", auth=JWTAuth())
def download_attachment(request, todo_id: int):
    todo = get_object_or_404(Todo, id=todo_id)
    _assert_owner_or_admin(request.auth, todo)
    if not todo.attachment:
        raise HttpError(404, "No attachment for this todo")
    file_path = todo.attachment.path  # works with local storage
    return FileResponse(open(file_path, "rb"), filename=os.path.basename(file_path))
