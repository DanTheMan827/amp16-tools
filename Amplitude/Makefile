.DEFAULT_GOAL := all
.DELETE_ON_ERROR:
.SUFFIXES:

PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
ELF    ?= inputs/EBOOT.elf
V100   ?= inputs/01.00/eboot.bin
V101   ?= inputs/01.01/eboot.bin
-include config.mk

SRC := source/core/src
OBJ := build/obj
WORK := build/work
OUT := build/patches
RPC := $(OUT)/RPCS3/Amplitude.yml
XML := $(OUT)/shadPS4/Amplitude.xml $(OUT)/GoldHEN/CUSA02480.xml
export AMP_OBJECTS := $(CURDIR)/$(OBJ)
export PYTHONDONTWRITEBYTECODE := 1
export CC
export ZIG_GLOBAL_CACHE_DIR := $(CURDIR)/build/zig-cache
export TMPDIR := $(CURDIR)/build/tmp

.PHONY: all ps3 ps4 core test check verify package clean help compare verify-ps3 verify-ps4
all: ps3 ps4
ps3: $(RPC)
ps4: $(XML)
core: build/core-ps3.stamp build/core-ps4.stamp
check: all test
verify: verify-ps3 verify-ps4
verify-ps3: ps3
	"$(PYTHON)" build.py verify ps3 "$(ELF)"
verify-ps4: ps4
	"$(PYTHON)" build.py verify ps4 "$(V100)" "$(V101)"
compare: all
	diff -r patches $(OUT)

build/tmp:
	@mkdir -p $@

# Compile once per CPU and feature. The two PS4 links share relocatable objects.
PPC := "$(PYTHON)" -m ziglang cc
COMMON := -ffreestanding -fPIC -fno-stack-protector -fno-builtin -fno-jump-tables -Wall -Werror
PPCFLAGS := -DAMP_PS3 -g0
XFLAGS := -DAMP_PS4 -Os $(COMMON) -fvisibility=hidden -fno-stack-clash-protection \
          -fcf-protection=none -fno-asynchronous-unwind-tables -fno-unwind-tables \
          -mno-red-zone -mno-avx
REG := registration.o scan.o io.o
PS3 := $(addprefix $(OBJ)/ps3/, $(addprefix registration/,entry.o $(REG)) $(addprefix refresh/,entry.o $(REG)) \
       text_dta/entry.o text_dta/dta.o \
       preview/entry.o preview/preview.o speed/entry.o speed/scroll.o wrap/entry.o wrap/scroll.o)
PS4 := $(addprefix $(OBJ)/ps4/, $(addprefix registration/,entry.o $(REG) pfs.o) \
       text_dta/dta.o preview/preview.o speed/entry.o speed/scroll.o wrap/entry.o wrap/scroll.o)
# The PS3 boot payload omits the refresh code, which has its own payload.
$(OBJ)/ps3/registration/%: EXTRA += -DAMP_BOOT_ONLY
$(OBJ)/ps3/speed/entry.o: EXTRA += -DCONTINUE=0x7eaea0
$(OBJ)/ps3/wrap/entry.o: EXTRA += -DCONTINUE=0x7eaea4
$(filter %/speed/entry.o %/speed/scroll.o,$(PS3) $(PS4)): EXTRA += -DSET_SPEED
$(filter %/wrap/entry.o %/wrap/scroll.o,$(PS3) $(PS4)): EXTRA += -DSET_WRAP
$(filter-out $(OBJ)/ps4/registration/%,$(PS4)): EXTRA += -mgeneral-regs-only

input = $(firstword $(filter %.S %.c,$^))
# Keep the directory layout and dependency files local to build/.
define sources
$(OBJ)/$(1)/registration/entry.o: $(SRC)/$(1)/registration.S
$(OBJ)/$(1)/registration/registration.o: $(SRC)/registration.c
$(OBJ)/$(1)/registration/scan.o: $(SRC)/$(1)/scan.c
$(OBJ)/$(1)/registration/io.o: $(SRC)/$(1)/io.c
$(OBJ)/$(1)/preview/preview.o: $(SRC)/preview.c
$(OBJ)/$(1)/speed/entry.o $(OBJ)/$(1)/wrap/entry.o: $(SRC)/$(1)/ui.S
$(OBJ)/$(1)/speed/scroll.o $(OBJ)/$(1)/wrap/scroll.o: $(SRC)/scroll.c
endef
$(foreach cpu,ps3 ps4,$(eval $(call sources,$(cpu))))
$(OBJ)/ps3/refresh/entry.o: $(SRC)/ps3/refresh.S
$(OBJ)/ps3/refresh/registration.o: $(SRC)/registration.c
$(OBJ)/ps3/refresh/scan.o: $(SRC)/ps3/scan.c
$(OBJ)/ps3/refresh/io.o: $(SRC)/ps3/io.c
$(OBJ)/ps3/text_dta/entry.o: $(SRC)/ps3/text_dta.S
$(OBJ)/ps3/text_dta/dta.o $(OBJ)/ps4/text_dta/dta.o: $(SRC)/dta.c
$(OBJ)/ps4/registration/pfs.o: $(SRC)/ps4/pfs.c
$(OBJ)/ps3/preview/entry.o: $(SRC)/ps3/preview.S

CONFIG := Makefile $(wildcard config.mk)
$(PS3) $(PS4): $(CONFIG) | build/tmp
	@mkdir -p $(@D)
	$(COMPILER) $(EXTRA) -MMD -MP -MF $(@:.o=.d) -MT $@ -c "$(input)" -o "$@"
$(PS3): COMPILER = $(PPC) $(PPCFLAGS) $(if $(filter %.S,$(input)),-target powerpc64-freestanding-none,-target powerpc-freestanding-none -Oz $(COMMON) -Wmissing-prototypes)
$(PS4): COMPILER = $(CC) $(XFLAGS) $(if $(filter %.c,$(input)),-Wmissing-prototypes)
-include $(PS3:.o=.d) $(PS4:.o=.d)

# Stage tools and test fixtures outside the source tree. The tools write their
# intermediate links, YAML fragments and per-version XML next to these copies.
$(WORK)/%: source/% | build/tmp
	@mkdir -p $(@D)
	@cp "$<" "$@"
stage = $(patsubst source/%,$(WORK)/%,$(1))
TOOLS := $(call stage,$(wildcard source/core/tools/*.py) source/core/build.py $(SRC)/features.h)
TESTS := $(call stage,source/core/test.py $(wildcard source/core/tests/*.py source/core/tests/*.c \
         source/core/tests/fixture/ps4/custom_songs/sample/* $(SRC)/*.[ch] $(SRC)/ps4/*.[chS] $(SRC)/ps3/*.[hcS]))
build/core-ps3.stamp: $(PS3) $(TOOLS)
	"$(PYTHON)" $(WORK)/core/build.py ps3
	@touch $@
build/core-ps4.stamp: $(PS4) $(TOOLS) $(call stage,$(wildcard $(SRC)/ps4/*.ld))
	"$(PYTHON)" $(WORK)/core/build.py ps4
	@touch $@
test: core $(TESTS)
	"$(PYTHON)" $(WORK)/core/test.py

BACKER := $(WORK)/backer/build_backer.py
UNLOCK := $(WORK)/unlocks/build.py
CHEATS := $(WORK)/cheats/build.py
INTRO := $(WORK)/intro/build.py
COMMON_DEPS := $(CHEATS) $(INTRO) $(CONFIG) $(BACKER) $(UNLOCK) build.py
$(RPC): build/core-ps3.stamp $(COMMON_DEPS) combine_rpc.py
	"$(PYTHON)" $(BACKER) --ps3
	"$(PYTHON)" $(UNLOCK) --ps3
	"$(PYTHON)" $(CHEATS) --ps3
	"$(PYTHON)" $(INTRO) --ps3
	"$(PYTHON)" build.py assemble ps3
$(XML) &: build/core-ps4.stamp $(COMMON_DEPS)
	"$(PYTHON)" $(BACKER) --ps4
	"$(PYTHON)" $(UNLOCK) --ps4
	"$(PYTHON)" $(CHEATS) --ps4
	"$(PYTHON)" $(INTRO) --ps4
	"$(PYTHON)" build.py assemble ps4

package: check
	"$(PYTHON)" package.py
clean:
	rm -rf build
help:
	@echo 'make [all|ps3|ps4]  Generate patches in build/patches'
	@echo 'make core           Build core hooks without game executables'
	@echo 'make test           Build core and run simulations without game executables'
	@echo 'make check          Build all patches and run tests'
	@echo 'make compare        Compare generated patches to the included release'
	@echo 'make verify         Verify both consoles against original executables'
	@echo 'make verify-ps3     Verify with ELF'
	@echo 'make verify-ps4     Verify with V100 and V101'
	@echo 'make package        Build, test and create both ZIPs under build/dist'
	@echo 'make clean          Remove generated build files'
	@echo 'Only verification uses ELF, V100 and V101. Set them in config.mk or on the command line.'
