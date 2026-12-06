"""Review rating cache signals live in ``products.models``.

They are registered there with ``@receiver`` so they are loaded as soon as the
product models are imported. This module intentionally contains no additional
handlers, but keeps the conventional signals import path available.
"""
