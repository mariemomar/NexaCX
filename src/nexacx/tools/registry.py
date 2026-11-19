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
    },
    {
        "type": "function",
        "function": {
            "name": "request_refund",
            "description": (
                "Submit a refund request for an authenticated customer's order or invoice to be "
                "reviewed and approved by a human with billing permissions. Does not immediately "
                "issue a refund; creates a request pending human approval."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "UUID of the order to request a refund for (optional)."
                    },
                    "invoice_id": {
                        "type": "string",
                        "description": "UUID of the invoice to request a refund for (optional)."
                    },
                    "reason": {
                        "type": "string",
                        "description": "Customer's reason for requesting the refund."
                    }
                },
                "required": ["reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_refund_status",
            "description": (
                "Check the status and review details of a customer's refund request "
                "(such as pending_approval, approved, rejected, or processed). "
                "Pass refund_id, invoice_id, or order_id if provided, or omit all to "
                "check the customer's most recent refund request."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "refund_id": {
                        "type": "string",
                        "description": "UUID of a specific refund request (optional)."
                    },
                    "invoice_id": {
                        "type": "string",
                        "description": "UUID of the invoice linked to the refund request (optional)."
                    },
                    "order_id": {
                        "type": "string",
                        "description": "UUID of the order linked to the refund request (optional)."
                    }
                },
                "required": []
            }
        }
    }
]