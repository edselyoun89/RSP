"""Контроллеры отвечают за HTTP, правила обслуживания находятся в Library."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from .access import PROTECTED, authenticated, librarian, reader
from .handling import Error

from . import dto

router = APIRouter(prefix="/api/v1")


def created(response, path, item):
    key = item["id"] if isinstance(item, dict) else item.id
    response.headers["Location"] = f"/api/v1/{path}/{key}"
    return item


@router.post("/auth/register", status_code=201, response_model=dto.UserOut)
def register(data: dto.RegisterRequest, request: Request, response: Response):
    user = request.app.state.auth.register(data.full_name, data.email, data.password.get_secret_value())
    return created(response, "users", user)


@router.post("/auth/login", response_model=dto.Token, responses={401: {"model": Error}})
def login(data: dto.LoginRequest, request: Request):
    return request.app.state.auth.login(data.email, data.password.get_secret_value())


@router.get("/references", response_model=dto.References)
def directory(request: Request):
    return request.app.state.service.references()


@router.post("/authors", status_code=201, response_model=dto.Ref,
             responses=PROTECTED, dependencies=[Depends(librarian)])
def author(data: dto.Name, request: Request, response: Response):
    return created(response, "authors", request.app.state.service.reference("authors", data.name))


@router.post("/genres", status_code=201, response_model=dto.Ref,
             responses=PROTECTED, dependencies=[Depends(librarian)])
def genre(data: dto.GenreName, request: Request, response: Response):
    return created(response, "genres", request.app.state.service.reference("genres", data.name))


@router.get("/books", response_model=dto.Page)
def books(request: Request, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
          q: str = Query("", max_length=120), genre: str | None = Query(None, max_length=80), available: bool = False):
    return request.app.state.service.search(limit, offset, q, genre, available)


@router.post("/books", status_code=201, response_model=dto.BookOut,
             responses=PROTECTED, dependencies=[Depends(librarian)])
def add_book(data: dto.BookWrite, request: Request, response: Response):
    book = request.app.state.service.save_book(**data.model_dump())
    return created(response, "books", book)


@router.get("/books/{bookId}", response_model=dto.BookOut)
def book(bookId: UUID, request: Request):
    return request.app.state.service.book(bookId)


@router.put("/books/{bookId}", response_model=dto.BookOut,
             responses=PROTECTED, dependencies=[Depends(librarian)])
def edit_book(bookId: UUID, data: dto.BookWrite, request: Request):
    return request.app.state.service.save_book(bookId, **data.model_dump())


@router.delete("/books/{bookId}", status_code=204,
             responses=PROTECTED, dependencies=[Depends(librarian)])
def delete_book(bookId: UUID, request: Request):
    request.app.state.service.delete_book(bookId)


@router.post("/reservations", status_code=201, response_model=dto.ReservationOut, responses=PROTECTED)
def reserve(data: dto.Reserve, request: Request, response: Response, user=Depends(reader)):
    item = request.app.state.service.reserve(user.id, data.copy_id, data.hours)
    return created(response, "reservations", item)


@router.get("/reservations/{reservationId}", response_model=dto.ReservationOut, responses=PROTECTED)
def reservation(reservationId: UUID, request: Request, user=Depends(authenticated)):
    return request.app.state.service.reservation(reservationId, user)


@router.post("/reservations/{reservationId}/cancel", response_model=dto.ReservationOut, responses=PROTECTED)
def cancel(reservationId: UUID, request: Request, user=Depends(authenticated)):
    return request.app.state.service.reservation(reservationId, user, cancel=True)


@router.delete("/reservations/{reservationId}", status_code=204, responses=PROTECTED)
def remove_reservation(reservationId: UUID, request: Request, user=Depends(authenticated)):
    request.app.state.service.reservation(reservationId, user, cancel=True)


@router.get("/me/reservations", response_model=list[dto.ReservationOut], responses=PROTECTED)
def reservations(request: Request, user=Depends(reader)):
    return request.app.state.service.my_reservations(user.id)


@router.post("/loans", response_model=dto.LoanOut, status_code=201,
             responses=PROTECTED, dependencies=[Depends(librarian)])
def issue(data: dto.Issue, request: Request, response: Response):
    loan = request.app.state.service.issue(**data.model_dump())
    return created(response, "loans", loan)


@router.get("/me/loans", response_model=list[dto.LoanOut], responses=PROTECTED)
def loans(request: Request, user=Depends(reader)):
    return request.app.state.service.my_loans(user.id)


@router.post("/loans/{loanId}/return", response_model=dto.LoanOut,
             responses=PROTECTED, dependencies=[Depends(librarian)])
def give_back(loanId: UUID, request: Request, damaged: bool = False):
    return request.app.state.service.give_back(loanId, damaged)


@router.get("/fines", response_model=list[dto.FineOut],
             responses=PROTECTED, dependencies=[Depends(librarian)])
def fines(request: Request):
    return request.app.state.service.fines()


@router.get("/users/{userId}", response_model=dto.UserOut, responses=PROTECTED)
def profile(userId: UUID, request: Request, user=Depends(authenticated)):
    return request.app.state.service.profile(userId, user)


@router.get("/authors/{authorId}", response_model=dto.Ref)
def get_author(authorId: UUID, request: Request):
    return request.app.state.service.reference_by_id("authors", authorId)


@router.get("/genres/{genreId}", response_model=dto.Ref)
def get_genre(genreId: UUID, request: Request):
    return request.app.state.service.reference_by_id("genres", genreId)


@router.get("/loans/{loanId}", response_model=dto.LoanOut, responses=PROTECTED)
def loan(loanId: UUID, request: Request, user=Depends(authenticated)):
    return request.app.state.service.loan(loanId, user)
