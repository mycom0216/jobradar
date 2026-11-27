"""`python -m jobradar` 로 실행할 수 있게 해 주는 진입점."""
import sys

from .cli import main

sys.exit(main())
