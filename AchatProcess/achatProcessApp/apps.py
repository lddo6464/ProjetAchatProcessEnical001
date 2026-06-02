from django.apps import AppConfig


class AchatprocessappConfig(AppConfig):
    name = 'achatProcessApp'
    
    def ready(self):
        import achatProcessApp.signals
