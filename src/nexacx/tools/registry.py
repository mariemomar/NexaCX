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

    }
]