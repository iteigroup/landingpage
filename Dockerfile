FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; pip install --no-cache-dir -r requirements.txt && useradd -m ei && mkdir -p data/media staticfiles && chown -R ei data staticfiles
COPY --chown=ei:ei events events
COPY --chown=ei:ei portal portal
COPY --chown=ei:ei manage.py .
USER ei
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["sh","-ec","python manage.py migrate && python manage.py staffgroup && python manage.py collectstatic --noinput && exec gunicorn portal.wsgi:application -b 0.0.0.0:8000 --workers 2"]
