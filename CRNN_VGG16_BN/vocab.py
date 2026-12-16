"""Vocabulary used by the `crnn_vgg16_bn` recognition model.

docTR's french vocabulary (VOCABS["french"], 126 characters).
Index i in this string corresponds to output class i. The CTC blank is
appended AFTER the vocabulary (class index = len(FRENCH_VOCAB) = 126).

The model is configured for docTR's french `crnn_vgg16_bn` checkpoint, which was
trained with exactly this vocabulary, so all of its weights (including the
`linear` head) load as-is.
"""

FRENCH_VOCAB = (
    "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~°£€¥¢฿"
    "àâéèêëîïôùûüçÀÂÉÈÊËÎÏÔÙÛÜÇ"
)

DEFAULT_VOCAB = FRENCH_VOCAB

__all__ = ["FRENCH_VOCAB", "DEFAULT_VOCAB"]
