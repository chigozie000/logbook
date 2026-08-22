
import secrets



def generate_secrete()-> str:
    """generete a random token?secrete it is necessary in csrf protection"""
    return secrets.token_urlsafe(32)



def verify_secrets(a:str, b:str)-> bool:
    """_summary_
    validate secrets a and b, where a----header X-CSRFToken, b----cookie csrf_token
    Args:
        a (str): _a----header X-CSRFToken_
        b (str): _cookie csrf_token_
    """
    return secrets.compare_digest(a,b)

