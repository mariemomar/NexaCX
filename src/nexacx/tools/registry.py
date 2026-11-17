AVAILABLE_TOOLS = [
    {
        "type" : "function" , 
        "function":{
            "name" : "get_order",
            "description" : "Retrieve details of a specific order placed by the customer",
            "parameters":{
                "type" : "object",
                "properties" :{
                    "order_id":{
                        "type": "string",
                        "format" : "uuid",
                        "description" : "uuid of the order"
                    }
                },
                "required" : ["order_id"]
            }
        }

    }
]