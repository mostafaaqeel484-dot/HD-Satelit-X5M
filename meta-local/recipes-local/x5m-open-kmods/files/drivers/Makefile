# Wrapper for the independent, public X5M modules only.
# GX1137 is deliberately excluded: gx1137-core.o_shipped is a private vendor object.
KERNEL_SRC ?= /lib/modules/$(shell uname -r)/build
SUBDIRS := display seckey irwakeup nim

.PHONY: all modules modules_install clean
all: modules

modules:
	@set -e; for d in $(SUBDIRS); do \
		$(MAKE) -C "$(KERNEL_SRC)" O="$(O)" M="$(CURDIR)/$$d" modules; \
	done

modules_install:
	@set -e; for d in $(SUBDIRS); do \
		$(MAKE) -C "$(KERNEL_SRC)" O="$(O)" M="$(CURDIR)/$d" \
			MODLIB="$(MODLIB)" INSTALL_MOD_PATH="$(INSTALL_MOD_PATH)" \
			DEPMOD="$(DEPMOD)" INSTALL_FW_PATH="$(INSTALL_FW_PATH)" modules_install; \
	done

clean:
	@set -e; for d in $(SUBDIRS); do \
		$(MAKE) -C "$(KERNEL_SRC)" O="$(O)" M="$(CURDIR)/$$d" clean; \
	done
