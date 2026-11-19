AVAILABLE_TOOLS = [
    {
        "type" : "function" , 
        "function":{
            "name" : "get_order",
            "description" : "Retrieve the customer's three most recent orders, or a specific order if an order_id is provided. For general or recent order-history requests, omit order_id. The verified customer identity is supplied securely by the system.",
            "parameters":{
                "type" : "object",
                "properties" :{
                    "order_id":{
                        "type": "string",
                        "format" : "uuid",
                        "description" : "Optional UUID for a specific order. Omit this for the customer's recent orders."
                    }
                },
                "required" : []
            }
        }

    },
    {
        "type": "function",
        "function": {
            "name": "check_payment_status",
            "description": (
                "Check whether a payment was accepted, pending, failed, or refunded for the "
                "authenticated customer's invoices. Pass invoice_id or payment_id if provided, "
                "or omit both to check the customer's most recent payment."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "invoice_id": {
                        "type": "string",
                        "description": "UUID of the invoice associated with the payment (optional)."
                    },
                    "payment_id": {
                        "type": "string",
                        "description": "UUID of a specific payment record (optional)."
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_invoice",
            "description": (
                "Retrieve invoice details and billing status for the authenticated customer. "
                "Pass invoice_id if provided, or omit it to retrieve the customer's most recent invoice."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "invoice_id": {
                        "type": "string",
                        "description": "UUID of a specific invoice. Omit if the user asks for their latest or most recent invoice."
                    }
                },
                "required": []
            }
        }
    }
]