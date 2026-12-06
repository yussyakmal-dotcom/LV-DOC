{
    'name': 'Purchase Product UoM',
    'version': '20.0.2.0.0',
    'category': 'Purchases',
    'license': 'LGPL-3',
    'depends': ['purchase_stock'],
    'data': [
        'security/ir.access.csv',
        'views/purchase_uom_conversion_views.xml',
        'views/purchase_normalization_views.xml',
        'views/mixed_receipt_views.xml',
        'report/purchase_normalization_report.xml',
    ],
    'installable': True,
    'application': True,
}
