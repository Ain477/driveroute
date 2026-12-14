"""OpenAPI 3 description of the fuel route API, served as JSON."""

_ERROR = {'type': 'object', 'properties': {'error': {'type': 'string'}, 'detail': {'type': 'string'}}}

SPEC = {
    'openapi': '3.0.3',
    'info': {
        'title': 'Fuel Route API',
        'version': '1.0.0',
        'description': (
            'Plans a driving route inside the USA and the cost-optimal fuel stops for a truck '
            'with a 50-gallon tank (500 miles at 10 MPG). Returns the route as GeoJSON, every '
            'candidate station on it, and the total fuel cost.'
        ),
    },
    'paths': {
        '/api/route/': {
            'get': {
                'summary': 'Plan a route with fuel stops',
                'parameters': [
                    {
                        'name': 'start',
                        'in': 'query',
                        'required': True,
                        'description': 'Place name such as "Dallas, TX", or "lat,lng".',
                        'schema': {'type': 'string'},
                        'example': 'Dallas, TX',
                    },
                    {
                        'name': 'finish',
                        'in': 'query',
                        'required': True,
                        'description': 'Place name such as "Chicago, IL", or "lat,lng".',
                        'schema': {'type': 'string'},
                        'example': 'Chicago, IL',
                    },
                    {
                        'name': 'tank_gallons',
                        'in': 'query',
                        'required': False,
                        'description': 'Usable tank size in gallons (1-500). Defaults to 50.',
                        'schema': {'type': 'number', 'minimum': 1, 'maximum': 500, 'default': 50},
                        'example': 50,
                    },
                    {
                        'name': 'mpg',
                        'in': 'query',
                        'required': False,
                        'description': (
                            'Fuel economy in miles per gallon (1-100). Defaults to 10. '
                            'The range is tank_gallons times mpg.'
                        ),
                        'schema': {'type': 'number', 'minimum': 1, 'maximum': 100, 'default': 10},
                        'example': 10,
                    },
                ],
                'responses': {
                    '200': {
                        'description': 'Trip plan',
                        'content': {'application/json': {'schema': {'$ref': '#/components/schemas/TripPlan'}}},
                    },
                    '400': {
                        'description': (
                            'Missing input, unknown place, outside the USA, '
                            'or tank_gallons/mpg out of range or not a number'
                        ),
                        'content': {'application/json': {'schema': {'$ref': '#/components/schemas/Error'}}},
                    },
                    '422': {
                        'description': 'A stretch longer than the range has no fuel station',
                        'content': {'application/json': {'schema': {'$ref': '#/components/schemas/Error'}}},
                    },
                    '502': {
                        'description': 'Routing service failed or is not configured',
                        'content': {'application/json': {'schema': {'$ref': '#/components/schemas/Error'}}},
                    },
                },
            },
        },
    },
    'components': {
        'schemas': {
            'Error': _ERROR,
            'Leg': {
                'type': 'object',
                'properties': {
                    'from': {'type': 'string'},
                    'to': {'type': 'string'},
                    'route_miles': {'type': 'number'},
                    'detour_miles': {'type': 'number'},
                },
            },
            'CheaperAhead': {
                'type': 'object',
                'nullable': True,
                'properties': {
                    'name': {'type': 'string'},
                    'city': {'type': 'string'},
                    'state': {'type': 'string'},
                    'price_per_gallon': {'type': 'number'},
                    'miles_ahead': {'type': 'number'},
                },
            },
            'FuelStop': {
                'type': 'object',
                'properties': {
                    'name': {'type': 'string'},
                    'address': {'type': 'string'},
                    'city': {'type': 'string'},
                    'state': {'type': 'string'},
                    'lat': {'type': 'number'},
                    'lng': {'type': 'number'},
                    'mile_marker': {'type': 'number'},
                    'miles_from_previous_stop': {'type': 'number'},
                    'detour_miles': {'type': 'number'},
                    'price_per_gallon': {'type': 'number'},
                    'gallons': {'type': 'number'},
                    'cost': {'type': 'number'},
                    'cheaper_ahead': {'$ref': '#/components/schemas/CheaperAhead'},
                },
            },
            'Station': {
                'type': 'object',
                'properties': {
                    'name': {'type': 'string'},
                    'address': {'type': 'string'},
                    'city': {'type': 'string'},
                    'state': {'type': 'string'},
                    'lat': {'type': 'number'},
                    'lng': {'type': 'number'},
                    'mile_marker': {'type': 'number'},
                    'price_per_gallon': {'type': 'number'},
                    'detour_miles': {'type': 'number'},
                    'chosen': {'type': 'boolean'},
                    'cheaper_ahead': {'$ref': '#/components/schemas/CheaperAhead'},
                },
            },
            'TripPlan': {
                'type': 'object',
                'properties': {
                    'route': {
                        'type': 'object',
                        'properties': {
                            'type': {'type': 'string', 'example': 'LineString'},
                            'coordinates': {
                                'type': 'array',
                                'items': {'type': 'array', 'items': {'type': 'number'}},
                                'description': '[lng, lat] pairs, simplified for display',
                            },
                            'distance_miles': {'type': 'number'},
                            'duration_minutes': {'type': 'number'},
                        },
                    },
                    'fuel_stops': {'type': 'array', 'items': {'$ref': '#/components/schemas/FuelStop'}},
                    'all_stations': {'type': 'array', 'items': {'$ref': '#/components/schemas/Station'}},
                    'legs': {'type': 'array', 'items': {'$ref': '#/components/schemas/Leg'}},
                    'total_gallons': {'type': 'number'},
                    'total_fuel_cost': {'type': 'number'},
                    'total_distance_miles': {'type': 'number'},
                    'fuel_estimate': {
                        'type': 'object',
                        'description': (
                            'Assumes the truck starts with a full tank. '
                            'Gallons burned on the trip, and what they would cost at the cheapest '
                            'station near the route. '
                            'Shown when no stop is needed, because total_fuel_cost is then $0.'
                        ),
                        'properties': {
                            'assumes_full_tank_at_start': {'type': 'boolean', 'example': True},
                            'tank_gallons': {'type': 'number', 'example': 50},
                            'gallons_used': {'type': 'number', 'example': 46.93},
                            'cheapest_price_per_gallon': {'type': 'number', 'nullable': True, 'example': 2.82},
                            'estimated_cost': {'type': 'number', 'nullable': True, 'example': 132.36},
                        },
                    },
                    'mpg': {'type': 'number', 'example': 10},
                    'tank_gallons': {'type': 'number', 'example': 50},
                    'range_miles': {'type': 'number', 'example': 500},
                },
            },
        }
    },
}
