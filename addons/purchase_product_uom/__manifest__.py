{
    'name': 'Purchase Product UoM',
    'version': '20.0.1.0.3',
    'category': 'Purchases',
    'license': 'LGPL-3',
    'depends': ['purchase'],
    'data': [
        'security/ir.access.csv',
        'views/purchase_uom_conversion_views.xml',
    ],
    'installable': True,
    'application': True,
}
