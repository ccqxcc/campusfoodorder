"""注册所有 Blueprint（URL 与原先 @app.route 全路径一致）"""


def register_blueprints(app):
    from .merchant_auth import bp as merchant_auth_bp
    from .merchant_food import bp as merchant_food_bp
    from .merchant_info import bp as merchant_info_bp
    from .merchant_order import bp as merchant_order_bp
    from .merchant_statistics import bp as merchant_statistics_bp
    from .console_settings import bp as console_settings_bp
    from .console_finance import bp as console_finance_bp
    from .console_statistics import bp as console_statistics_bp
    from .system_config import bp as system_config_bp
    from .upload import bp as upload_bp
    from .user_address import bp as user_address_bp
    from .user_auth import bp as user_auth_bp
    from .user_cart import bp as user_cart_bp
    from .user_favorites import bp as user_favorites_bp
    from .user_group_order import bp as user_group_order_bp
    from .user_merchant import bp as user_merchant_bp
    from .user_order import bp as user_order_bp

    blueprints = (
        user_auth_bp,
        user_address_bp,
        user_merchant_bp,
        user_cart_bp,
        user_group_order_bp,
        user_order_bp,
        user_favorites_bp,
        merchant_auth_bp,
        merchant_info_bp,
        merchant_food_bp,
        merchant_order_bp,
        merchant_statistics_bp,
        upload_bp,
        system_config_bp,
        console_settings_bp,
        console_statistics_bp,
        console_finance_bp,
    )
    for bp in blueprints:
        app.register_blueprint(bp)
