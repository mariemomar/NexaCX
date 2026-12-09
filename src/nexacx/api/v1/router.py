from fastapi import APIRouter

from .endpoints import (auth_router,team_router,customers_router,
                        order_router,invoice_router,payment_router,refund_router,
                        otp_router,chat_router,knowledge_router, audit_router)


api_router = APIRouter()

# Include the auth router
api_router.include_router(auth_router)
api_router.include_router(team_router)
api_router.include_router(customers_router)
api_router.include_router(order_router)
api_router.include_router(invoice_router)
api_router.include_router(payment_router)
api_router.include_router(refund_router)
api_router.include_router(chat_router)
api_router.include_router(otp_router)
api_router.include_router(knowledge_router)
api_router.include_router(audit_router)
