from storages.backends.s3 import S3Storage


class R2MediaStorage(S3Storage):
    location = "media"
    default_acl = None
    file_overwrite = False
    querystring_auth = False

