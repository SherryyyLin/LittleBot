import storage


if storage.getmount('/').readonly:
    print('Little Robot Lab: maintenance mode. Motors disabled. Eject and RESET after editing.')
else:
    from robot.app import run
    run()
