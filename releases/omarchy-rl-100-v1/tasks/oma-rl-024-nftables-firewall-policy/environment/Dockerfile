FROM omarchy-sandbox:4.6
COPY setup.sh /tmp/omarchy-task-setup.sh
RUN chmod 700 /tmp/omarchy-task-setup.sh && bash /tmp/omarchy-task-setup.sh && rm -f /tmp/omarchy-task-setup.sh
USER omarchy
WORKDIR /home/omarchy
